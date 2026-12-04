"""Job posting management, NLP skill extraction, and ranked job matching backed by MongoDB."""

from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.database import get_db, next_sequence
from app.deps import get_current_user, require_roles
from app.models import UserRole, utcnow
from app.schemas import (
    ExtractSkillsRequest,
    JobCreateRequest,
    JobMatchDetailResponse,
    JobResponse,
    JobSkillInput,
    JobSkillResponse,
    JobUpdateRequest,
    MissingSkillDetail,
    PaginatedJobMatchesResponse,
)
from app.services.audit import record_audit_log
from app.services.nlp_pipeline import compute_text_embedding, extract_and_normalize_skills
from app.services.taxonomy import get_learning_suggestions
from app.workers.tasks import compute_matches_for_resume

router = APIRouter(prefix="/jobs", tags=["Jobs & Matching"])


def _serialize_job(job: dict) -> JobResponse:
    return JobResponse(
        job_id=job["job_id"],
        recruiter_id=job["recruiter_id"],
        title=job["title"],
        company=job["company"],
        description=job["description"],
        min_exp=float(job.get("min_exp", 0.0)),
        education_req=job.get("education_req"),
        location=job.get("location"),
        job_type=job.get("job_type", "Full-time"),
        is_active=bool(job.get("is_active", True)),
        posted_at=job["posted_at"],
        expires_at=job["expires_at"],
        skills=[
            JobSkillResponse(
                skill_id=s["skill_id"],
                skill_name=s["skill_name"],
                category=s["category"],
                is_mandatory=bool(s["is_mandatory"]),
                weight=float(s["weight"]),
            )
            for s in (job.get("skills") or [])
        ],
    )


def _get_or_create_skill(db: Database, skill_name: str) -> dict:
    clean = skill_name.strip()
    all_skills = list(db["skills"].find({}))
    for sk in all_skills:
        if sk["skill_name"].lower() == clean.lower():
            return sk
    for sk in all_skills:
        aliases = [a.strip().lower() for a in (sk.get("aliases") or "").split(",") if a.strip()]
        if clean.lower() in aliases:
            return sk

    new_sk = {
        "skill_id": next_sequence(db, "skills"),
        "skill_name": clean,
        "category": "Programming",
        "aliases": "",
    }
    db["skills"].insert_one(new_sk)
    return new_sk


def _build_job_skills_list(db: Database, skill_inputs: list[JobSkillInput]) -> list[dict]:
    result = []
    seen_ids: set[int] = set()
    for sk_in in skill_inputs:
        sk_obj = _get_or_create_skill(db, sk_in.skill_name)
        if sk_obj["skill_id"] not in seen_ids:
            seen_ids.add(sk_obj["skill_id"])
            result.append(
                {
                    "skill_id": sk_obj["skill_id"],
                    "skill_name": sk_obj["skill_name"],
                    "category": sk_obj["category"],
                    "is_mandatory": sk_in.is_mandatory,
                    "weight": 2.0 if sk_in.is_mandatory else 1.0,
                }
            )
    return result


@router.get("", response_model=list[JobResponse])
def list_jobs(
    mine_only: bool = False,
    include_inactive: bool = False,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """List active jobs (or recruiter's own postings)."""
    query: dict = {}
    if mine_only and current_user["role"] == UserRole.RECRUITER.value:
        query["recruiter_id"] = current_user["user_id"]
    elif not (include_inactive and current_user["role"] in (UserRole.ADMIN.value, UserRole.RECRUITER.value)):
        query["is_active"] = True
        query["expires_at"] = {"$gt": utcnow()}

    jobs = list(db["jobs"].find(query).sort("posted_at", DESCENDING))
    return [_serialize_job(j) for j in jobs]


@router.post("/extract-skills")
def extract_skills_from_description(
    payload: ExtractSkillsRequest,
    current_user: dict = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    """Suggest normalized skills from a job description using NLP (FR-5.3, TC-08)."""
    taxonomy = [
        {"skill_id": s["skill_id"], "skill_name": s["skill_name"], "category": s["category"], "aliases": s.get("aliases") or ""}
        for s in db["skills"].find({})
    ]
    found, coverage, records = extract_and_normalize_skills(payload.description, taxonomy)
    return {
        "suggested_skills": [
            {"skill_id": r["skill_id"], "skill_name": r["skill_name"], "category": r["category"], "is_mandatory": True}
            for r in records
        ],
        "skill_names": found,
        "coverage": coverage,
    }


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreateRequest,
    current_user: dict = Depends(require_roles(UserRole.RECRUITER)),
    db: Database = Depends(get_db),
):
    """Create a new job posting (BR-2: Recruiters only; 60-day auto-expiry)."""
    skill_inputs = list(payload.skills)
    if not skill_inputs:
        taxonomy = [
            {"skill_id": s["skill_id"], "skill_name": s["skill_name"], "category": s["category"], "aliases": s.get("aliases") or ""}
            for s in db["skills"].find({})
        ]
        found_names, _, _ = extract_and_normalize_skills(f"{payload.title} {payload.description}", taxonomy)
        skill_inputs = [JobSkillInput(skill_name=name, is_mandatory=True) for name in found_names]

    job_skills_list = _build_job_skills_list(db, skill_inputs)
    sk_names = [s["skill_name"] for s in job_skills_list]
    emb = compute_text_embedding(f"{payload.title} {payload.description} {' '.join(sk_names)}")

    now = utcnow()
    job_doc = {
        "job_id": next_sequence(db, "jobs"),
        "recruiter_id": current_user["user_id"],
        "title": payload.title.strip(),
        "company": payload.company.strip(),
        "description": payload.description.strip(),
        "min_exp": payload.min_exp,
        "education_req": payload.education_req,
        "location": payload.location.strip(),
        "job_type": payload.job_type,
        "is_active": True,
        "embedding_json": emb,
        "skills": job_skills_list,
        "posted_at": now,
        "expires_at": now + timedelta(days=60),
    }
    db["jobs"].insert_one(job_doc)

    for r in db["resumes"].find({"status": "completed"}):
        compute_matches_for_resume(db, r)

    record_audit_log(db, action="JOB_CREATE", user_id=current_user["user_id"], resource=f"job:{job_doc['job_id']}")
    return _serialize_job(job_doc)


@router.put("/{job_id}", response_model=JobResponse)
def update_job(
    job_id: int,
    payload: JobUpdateRequest,
    current_user: dict = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    """Edit or close own job posting (FR-5.2)."""
    job = db["jobs"].find_one({"job_id": job_id})
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if current_user["role"] == UserRole.RECRUITER.value and job["recruiter_id"] != current_user["user_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only edit your own job postings.")

    updates: dict = {}
    if payload.title is not None:
        updates["title"] = payload.title.strip()
    if payload.company is not None:
        updates["company"] = payload.company.strip()
    if payload.description is not None:
        updates["description"] = payload.description.strip()
    if payload.min_exp is not None:
        updates["min_exp"] = payload.min_exp
    if payload.education_req is not None:
        updates["education_req"] = payload.education_req
    if payload.location is not None:
        updates["location"] = payload.location.strip()
    if payload.job_type is not None:
        updates["job_type"] = payload.job_type
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active
    if payload.skills is not None:
        updates["skills"] = _build_job_skills_list(db, payload.skills)

    new_title = updates.get("title", job["title"])
    new_desc = updates.get("description", job["description"])
    new_skills = updates.get("skills", job.get("skills") or [])
    updates["embedding_json"] = compute_text_embedding(
        f"{new_title} {new_desc} {' '.join(s['skill_name'] for s in new_skills)}"
    )

    db["jobs"].update_one({"job_id": job_id}, {"$set": updates})
    updated_job = db["jobs"].find_one({"job_id": job_id})
    return _serialize_job(updated_job)


@router.delete("/{job_id}")
def delete_job(
    job_id: int,
    current_user: dict = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    """Delete a job posting (Recruiter own posting FR-5.2, or Admin FR-5.5)."""
    job = db["jobs"].find_one({"job_id": job_id})
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if current_user["role"] == UserRole.RECRUITER.value and job["recruiter_id"] != current_user["user_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only delete your own job postings.")
    db["match_results"].delete_many({"job_id": job_id})
    db["jobs"].delete_one({"job_id": job_id})
    record_audit_log(db, action="JOB_DELETE", user_id=current_user["user_id"], resource=f"job:{job_id}")
    return {"message": "Job deleted."}


@router.get("/matches", response_model=PaginatedJobMatchesResponse)
def get_job_matches(
    resume_id: Optional[int] = None,
    location: Optional[str] = None,
    job_type: Optional[str] = None,
    max_exp: Optional[float] = Query(None, ge=0.0, le=50.0),
    min_score: float = Query(0.0, ge=0.0, le=100.0),
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Return ranked job matches for the user's latest (or selected) resume (FR-6.1..6.7, BR-1)."""
    if resume_id is not None:
        resume = db["resumes"].find_one({"resume_id": resume_id, "user_id": current_user["user_id"]})
    else:
        resume = db["resumes"].find_one(
            {"user_id": current_user["user_id"], "status": "completed"},
            sort=[("uploaded_at", DESCENDING)],
        )
    if not resume:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No analyzed resume found. Please upload a resume first.",
        )

    now = utcnow()
    active_jobs = list(db["jobs"].find({"is_active": True, "expires_at": {"$gt": now}}))
    if not active_jobs:
        return PaginatedJobMatchesResponse(
            total=0, page=page, page_size=page_size, resume_id=resume["resume_id"], items=[]
        )

    jobs_map = {j["job_id"]: j for j in active_jobs}
    existing_job_ids = {
        mr["job_id"] for mr in db["match_results"].find({"resume_id": resume["resume_id"]}, {"job_id": 1})
    }
    if any(jid not in existing_job_ids for jid in jobs_map):
        compute_matches_for_resume(db, resume)

    match_rows = list(
        db["match_results"]
        .find({"resume_id": resume["resume_id"], "match_score": {"$gte": min_score}})
        .sort([("match_score", DESCENDING), ("skill_score", DESCENDING)])
    )

    filtered: list[tuple[dict, dict]] = []
    for mr in match_rows:
        job = jobs_map.get(mr["job_id"])
        if not job:
            continue
        if location and location.lower() not in (job.get("location") or "").lower():
            continue
        if job_type and job_type.lower() != (job.get("job_type") or "").lower():
            continue
        if max_exp is not None and float(job.get("min_exp", 0.0)) > max_exp:
            continue
        if search:
            q = search.lower()
            if (
                q not in job["title"].lower()
                and q not in job["company"].lower()
                and q not in job["description"].lower()
            ):
                continue
        filtered.append((mr, job))

    filtered.sort(key=lambda pair: (-pair[0]["match_score"], -pair[0]["skill_score"], -pair[1]["posted_at"].timestamp()))

    total = len(filtered)
    start = (page - 1) * page_size
    page_slice = filtered[start : start + page_size]

    items: list[JobMatchDetailResponse] = []
    for mr, job in page_slice:
        job_skills_by_name = {s["skill_name"]: s for s in (job.get("skills") or [])}
        gap_details: list[MissingSkillDetail] = []
        for sk_name in (mr.get("missing_skills") or []):
            js = job_skills_by_name.get(sk_name)
            cat = js["category"] if js else "Programming"
            is_mand = bool(js["is_mandatory"]) if js else False
            wt = float(js["weight"]) if js else 1.0
            gap_details.append(
                MissingSkillDetail(
                    skill_name=sk_name,
                    category=cat,
                    is_mandatory=is_mand,
                    weight=wt,
                    learning_resources=get_learning_suggestions(sk_name, cat),
                )
            )
        gap_details.sort(key=lambda d: (-d.weight, d.skill_name))

        items.append(
            JobMatchDetailResponse(
                match_id=mr["match_id"],
                job_id=job["job_id"],
                title=job["title"],
                company=job["company"],
                location=job.get("location"),
                job_type=job["job_type"],
                min_exp=float(job.get("min_exp", 0.0)),
                education_req=job.get("education_req"),
                description=job["description"],
                score=round(mr["match_score"]),
                raw_score=round(mr["match_score"], 1),
                fit_label=mr["fit_label"],
                skill_gap_warning=bool(mr.get("skill_gap_warning", False)),
                components={
                    "skill": mr["skill_score"],
                    "semantic": mr["semantic_score"],
                    "experience": mr["experience_score"],
                    "education": mr["education_score"],
                },
                matched_skills=mr.get("matched_skills") or [],
                missing_skills=mr.get("missing_skills") or [],
                skill_gap_details=gap_details,
                is_bookmarked=bool(mr.get("is_bookmarked", False)),
                posted_at=job["posted_at"],
            )
        )

    return PaginatedJobMatchesResponse(
        total=total,
        page=page,
        page_size=page_size,
        resume_id=resume["resume_id"],
        items=items,
    )


@router.post("/matches/{match_id}/bookmark")
def toggle_bookmark(
    match_id: int,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Bookmark or unbookmark a match result (Section 6.2)."""
    mr = db["match_results"].find_one({"match_id": match_id})
    if not mr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match record not found.")
    resume = db["resumes"].find_one({"resume_id": mr["resume_id"]})
    if not resume or resume["user_id"] != current_user["user_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    new_val = not bool(mr.get("is_bookmarked", False))
    db["match_results"].update_one({"match_id": match_id}, {"$set": {"is_bookmarked": new_val}})
    return {"match_id": match_id, "is_bookmarked": new_val}
