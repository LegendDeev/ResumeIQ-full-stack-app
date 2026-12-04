"""Resume upload, parsing, ATS analysis, profile edit, history, and PDF report export backed by MongoDB."""

import uuid
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Response, UploadFile, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.config import get_settings
from app.database import get_db, next_sequence
from app.deps import get_current_user
from app.models import UserRole, utcnow
from app.schemas import (
    MatchPreviewItem,
    ResumeAnalysisResponse,
    ResumeProfileEditRequest,
    ResumeSummaryItem,
)
from app.security import encrypt_bytes
from app.services.ats_scorer import compute_ats_analysis, interpret_ats_score
from app.services.audit import record_audit_log
from app.services.nlp_pipeline import compute_text_embedding, degree_label_to_level
from app.services.parser import FileValidationError, validate_file_signature_and_safety
from app.services.rate_limiter import rate_limit_dependency
from app.services.report_pdf import generate_analysis_pdf
from app.workers.tasks import compute_matches_for_resume, process_resume_pipeline, process_resume_task

router = APIRouter(prefix="/resume", tags=["Resumes & Analysis"])


def _build_analysis_response(db: Database, resume: dict) -> ResumeAnalysisResponse:
    profile = resume.get("parsed_json") or {}
    breakdown = resume.get("ats_breakdown") or {"format": 0, "keywords": 0, "content": 0, "completeness": 0}
    raw_score = float(resume.get("ats_score") or 0.0)
    display_score = round(raw_score)

    match_rows = list(
        db["match_results"]
        .find({"resume_id": resume["resume_id"]})
        .sort([("match_score", DESCENDING), ("skill_score", DESCENDING)])
    )
    job_ids = [mr["job_id"] for mr in match_rows]
    jobs_map = {
        j["job_id"]: j
        for j in db["jobs"].find({"job_id": {"$in": job_ids}, "is_active": True})
    }

    matches: list[MatchPreviewItem] = []
    for mr in match_rows:
        job = jobs_map.get(mr["job_id"])
        if not job:
            continue
        matches.append(
            MatchPreviewItem(
                job_id=job["job_id"],
                title=job["title"],
                company=job.get("company"),
                location=job.get("location"),
                job_type=job.get("job_type"),
                score=round(mr["match_score"]),
                raw_score=round(mr["match_score"], 1),
                fit_label=mr["fit_label"],
                skill_gap_warning=bool(mr.get("skill_gap_warning", False)),
                matched_skills=mr.get("matched_skills") or [],
                missing_skills=mr.get("missing_skills") or [],
                breakdown={
                    "skill": mr["skill_score"],
                    "semantic": mr["semantic_score"],
                    "experience": mr["experience_score"],
                    "education": mr["education_score"],
                },
            )
        )
        if len(matches) >= 10:
            break

    return ResumeAnalysisResponse(
        resume_id=resume["resume_id"],
        file_name=resume["file_name"],
        status=resume["status"],
        error_message=resume.get("error_message"),
        target_role=resume.get("target_role"),
        ats_score=display_score,
        ats_score_raw=round(raw_score, 1),
        ats_label=interpret_ats_score(raw_score),
        breakdown=breakdown,
        profile={
            "name": profile.get("name", ""),
            "email": profile.get("email", ""),
            "phone": profile.get("phone", ""),
            "links": profile.get("links", {}),
            "education": profile.get("education", []),
            "experience": profile.get("experience", []),
            "experience_years": profile.get("experience_years", 0.0),
            "projects": profile.get("projects", []),
            "certifications": profile.get("certifications", []),
            "skills": profile.get("skills", []),
        },
        skill_coverage=profile.get("skill_coverage", {}),
        formatting_issues=resume.get("formatting_issues") or [],
        missing_target_keywords=resume.get("missing_target_keywords") or [],
        suggestions=resume.get("suggestions") or [],
        matches=matches,
        uploaded_at=resume["uploaded_at"],
    )


@router.post(
    "/upload",
    response_model=ResumeSummaryItem,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_dependency("upload", max_requests=20, window_seconds=60))],
)
async def upload_resume(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    target_role: Optional[str] = Form(None),
    experience_level: Optional[str] = Form(None),
    preferred_location: Optional[str] = Form(None),
    async_mode: bool = Form(False),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Upload PDF/DOCX resume (<= 5 MB), encrypt at rest (AES-256), and run NLP/ATS pipeline."""
    settings = get_settings()

    existing_count = db["resumes"].count_documents({"user_id": current_user["user_id"]})
    if existing_count >= settings.max_resume_versions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Maximum limit of {settings.max_resume_versions} resume versions reached. Please delete an older version first.",
        )

    content = await file.read()
    try:
        validate_file_signature_and_safety(file.filename or "", content)
    except FileValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    safe_filename = f"{current_user['user_id']}_{uuid.uuid4().hex}.enc"
    dest_path = Path(settings.upload_dir) / safe_filename
    dest_path.write_bytes(encrypt_bytes(content))

    resume_id = next_sequence(db, "resumes")
    resume_doc = {
        "resume_id": resume_id,
        "user_id": current_user["user_id"],
        "file_name": Path(file.filename or "resume.pdf").name,
        "file_path": str(dest_path),
        "file_size": len(content),
        "target_role": target_role.strip() if target_role else None,
        "experience_level": experience_level.strip() if experience_level else None,
        "preferred_location": preferred_location.strip() if preferred_location else None,
        "raw_text": None,
        "ats_score": None,
        "ats_breakdown": None,
        "suggestions": [],
        "formatting_issues": [],
        "missing_target_keywords": [],
        "parsed_json": None,
        "embedding_json": None,
        "resume_skills": [],
        "status": "pending",
        "error_message": None,
        "uploaded_at": utcnow(),
    }
    db["resumes"].insert_one(resume_doc)

    if settings.use_celery:
        process_resume_task.delay(resume_id)
    elif async_mode:
        background_tasks.add_task(process_resume_pipeline, resume_id)
    else:
        process_resume_pipeline(resume_id, db=db)
        resume_doc = db["resumes"].find_one({"resume_id": resume_id})
        if resume_doc and resume_doc["status"] == "failed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=resume_doc.get("error_message") or "Could not extract readable text from resume.",
            )

    record_audit_log(
        db,
        action="RESUME_UPLOAD",
        user_id=current_user["user_id"],
        resource=f"resume:{resume_id}",
    )

    ats_val = resume_doc.get("ats_score")
    return ResumeSummaryItem(
        resume_id=resume_doc["resume_id"],
        file_name=resume_doc["file_name"],
        file_size=resume_doc["file_size"],
        target_role=resume_doc.get("target_role"),
        experience_level=resume_doc.get("experience_level"),
        preferred_location=resume_doc.get("preferred_location"),
        ats_score=ats_val,
        ats_score_display=round(ats_val) if ats_val is not None else None,
        status=resume_doc["status"],
        error_message=resume_doc.get("error_message"),
        uploaded_at=resume_doc["uploaded_at"],
    )


@router.get("/list", response_model=list[ResumeSummaryItem])
def list_my_resumes(current_user: dict = Depends(get_current_user), db: Database = Depends(get_db)):
    """List user's resume versions and ATS score trend (FR-2.5, FR-7.4)."""
    rows = list(
        db["resumes"]
        .find({"user_id": current_user["user_id"]})
        .sort("uploaded_at", DESCENDING)
    )
    return [
        ResumeSummaryItem(
            resume_id=r["resume_id"],
            file_name=r["file_name"],
            file_size=r["file_size"],
            target_role=r.get("target_role"),
            experience_level=r.get("experience_level"),
            preferred_location=r.get("preferred_location"),
            ats_score=r.get("ats_score"),
            ats_score_display=round(r["ats_score"]) if r.get("ats_score") is not None else None,
            status=r["status"],
            error_message=r.get("error_message"),
            uploaded_at=r["uploaded_at"],
        )
        for r in rows
    ]


@router.get("/{resume_id}/analysis", response_model=ResumeAnalysisResponse)
def get_resume_analysis(
    resume_id: int,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Get structured profile, ATS score breakdown, suggestions, and top matches (Appendix B)."""
    resume = db["resumes"].find_one({"resume_id": resume_id})
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    if resume["user_id"] != current_user["user_id"] and current_user["role"] != UserRole.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return _build_analysis_response(db, resume)


@router.put("/{resume_id}/profile", response_model=ResumeAnalysisResponse)
def update_extracted_profile(
    resume_id: int,
    payload: ResumeProfileEditRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Allow user to manually correct extracted fields and re-run ATS scoring & matching (FR-3.8, UC-02 A2)."""
    resume = db["resumes"].find_one({"resume_id": resume_id})
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    if resume["user_id"] != current_user["user_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    profile = dict(resume.get("parsed_json") or {})
    if payload.name is not None:
        profile["name"] = payload.name
    if payload.email is not None:
        profile["email"] = payload.email
    if payload.phone is not None:
        profile["phone"] = payload.phone
    if payload.links is not None:
        profile["links"] = payload.links
    if payload.education is not None:
        profile["education"] = payload.education
        max_lvl = 0
        for ed in payload.education:
            max_lvl = max(max_lvl, degree_label_to_level(str(ed.get("degree", ""))))
        profile["highest_degree_level"] = max_lvl
    if payload.experience is not None:
        profile["experience"] = payload.experience
    if payload.experience_years is not None:
        profile["experience_years"] = payload.experience_years
    if payload.projects is not None:
        profile["projects"] = payload.projects
    if payload.certifications is not None:
        profile["certifications"] = payload.certifications

    target_role = payload.target_role if payload.target_role is not None else resume.get("target_role")

    resume_skills_docs = resume.get("resume_skills") or []
    if payload.skills is not None:
        all_skills = {s["skill_name"].lower(): s for s in db["skills"].find({})}
        normalized_skills = []
        coverage: dict[str, int] = {}
        resume_skills_docs = []
        for raw_sk in payload.skills:
            clean = raw_sk.strip()
            if not clean:
                continue
            sk_obj = all_skills.get(clean.lower())
            if sk_obj:
                normalized_skills.append(sk_obj["skill_name"])
                cat = sk_obj["category"]
                coverage[cat] = coverage.get(cat, 0) + 1
                resume_skills_docs.append(
                    {
                        "skill_id": sk_obj["skill_id"],
                        "skill_name": sk_obj["skill_name"],
                        "category": cat,
                        "proficiency": "Proficient",
                        "years_exp": profile.get("experience_years", 0.0),
                    }
                )
            else:
                normalized_skills.append(clean)
                coverage["Other"] = coverage.get("Other", 0) + 1
        profile["skills"] = normalized_skills
        profile["skill_coverage"] = coverage

    settings_row = db["system_settings"].find_one({"_id": 1})
    rubric_weights = settings_row.get("ats_rubric_weights") if settings_row else None

    ats = compute_ats_analysis(
        raw_text=resume.get("raw_text") or "",
        profile=profile,
        page_count=int(profile.get("page_count", 1)),
        target_role=target_role,
        rubric_weights=rubric_weights,
    )

    emb = compute_text_embedding(f"{resume.get('raw_text') or ''} {' '.join(profile.get('skills', []))}")
    db["resumes"].update_one(
        {"resume_id": resume_id},
        {
            "$set": {
                "target_role": target_role,
                "parsed_json": profile,
                "embedding_json": emb,
                "ats_score": ats["ats_score_raw"],
                "ats_breakdown": ats["breakdown"],
                "suggestions": ats["suggestions"],
                "formatting_issues": ats["formatting_issues"],
                "missing_target_keywords": ats["missing_target_keywords"],
                "resume_skills": resume_skills_docs,
            }
        },
    )
    updated_resume = db["resumes"].find_one({"resume_id": resume_id})
    compute_matches_for_resume(db, updated_resume)
    return _build_analysis_response(db, updated_resume)


@router.get("/{resume_id}/report/pdf")
def download_pdf_report(
    resume_id: int,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Generate and stream downloadable PDF analysis, matches, and skill-gap report (FR-7.3, TC-11)."""
    resume = db["resumes"].find_one({"resume_id": resume_id})
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    if resume["user_id"] != current_user["user_id"] and current_user["role"] != UserRole.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    analysis = _build_analysis_response(db, resume)
    pdf_bytes = generate_analysis_pdf(
        resume_filename=analysis.file_name,
        ats_score=analysis.ats_score,
        ats_label=analysis.ats_label,
        breakdown=analysis.breakdown,
        profile=analysis.profile,
        suggestions=analysis.suggestions,
        matches=[m.model_dump() for m in analysis.matches],
    )
    safe_stem = Path(resume["file_name"]).stem.replace(" ", "_")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_stem}_ResumeIQ_Report.pdf"'},
    )


@router.delete("/{resume_id}")
def delete_resume(
    resume_id: int,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Delete a stored resume version and its encrypted file (FR-2.5)."""
    resume = db["resumes"].find_one({"resume_id": resume_id})
    if not resume:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    if resume["user_id"] != current_user["user_id"] and current_user["role"] != UserRole.ADMIN.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    p = Path(resume["file_path"])
    if p.exists():
        p.unlink(missing_ok=True)
    db["match_results"].delete_many({"resume_id": resume_id})
    db["resumes"].delete_one({"resume_id": resume_id})
    record_audit_log(db, action="RESUME_DELETE", user_id=current_user["user_id"], resource=f"resume:{resume_id}")
    return {"message": "Resume deleted."}
