"""Recruiter candidate ranking, filtering, shortlisting, and consent enforcement backed by MongoDB."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.database import get_db
from app.deps import require_roles
from app.models import UserRole
from app.schemas import RankedCandidateItem
from app.services.audit import record_audit_log
from app.workers.tasks import compute_matches_for_resume

router = APIRouter(prefix="/jobs", tags=["Recruiter Candidate Ranking"])


@router.get("/{job_id}/candidates", response_model=list[RankedCandidateItem])
def get_ranked_candidates(
    job_id: int,
    min_score: float = Query(0.0, ge=0.0, le=100.0),
    min_exp: float = Query(0.0, ge=0.0, le=50.0),
    skill: Optional[str] = None,
    shortlisted_only: bool = False,
    current_user: dict = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    """Return opted-in candidates ranked by match score for a recruiter's job (FR-8.1..8.4, BR-5)."""
    job = db["jobs"].find_one({"job_id": job_id})
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if current_user["role"] == UserRole.RECRUITER.value and job["recruiter_id"] != current_user["user_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only view candidates for your own jobs.")

    opted_in_users = {
        u["user_id"]: u
        for u in db["users"].find({"opt_in_recruiter": True, "is_active": True})
    }
    if not opted_in_users:
        return []

    opted_in_resumes = list(
        db["resumes"]
        .find({"user_id": {"$in": list(opted_in_users.keys())}, "status": "completed"})
        .sort("uploaded_at", DESCENDING)
    )

    latest_by_user: dict[int, dict] = {}
    for r in opted_in_resumes:
        if r["user_id"] not in latest_by_user:
            latest_by_user[r["user_id"]] = r

    for r in latest_by_user.values():
        has_match = db["match_results"].find_one({"resume_id": r["resume_id"], "job_id": job_id})
        if not has_match:
            compute_matches_for_resume(db, r)

    latest_resumes_map = {r["resume_id"]: r for r in latest_by_user.values()}
    if not latest_resumes_map:
        return []

    match_rows = list(
        db["match_results"]
        .find(
            {
                "job_id": job_id,
                "resume_id": {"$in": list(latest_resumes_map.keys())},
                "match_score": {"$gte": min_score},
            }
        )
        .sort([("match_score", DESCENDING), ("skill_score", DESCENDING)])
    )

    candidates: list[RankedCandidateItem] = []
    for mr in match_rows:
        if shortlisted_only and not mr.get("is_shortlisted", False):
            continue
        resume = latest_resumes_map.get(mr["resume_id"])
        if not resume:
            continue
        candidate = opted_in_users.get(resume["user_id"])
        if not candidate:
            continue

        profile = resume.get("parsed_json") or {}
        exp_years = float(profile.get("experience_years") or 0.0)
        if exp_years < min_exp:
            continue
        all_skills = profile.get("skills") or []
        if skill and not any(skill.lower() in s.lower() for s in all_skills):
            continue

        contact_ok = bool(candidate.get("consent_contact_sharing", False))
        candidates.append(
            RankedCandidateItem(
                match_id=mr["match_id"],
                resume_id=resume["resume_id"],
                candidate_id=candidate["user_id"],
                candidate_label=candidate["full_name"] if contact_ok else f"Candidate #{candidate['user_id']}",
                full_name=candidate["full_name"] if contact_ok else None,
                email=candidate["email"] if contact_ok else None,
                phone=profile.get("phone") if contact_ok else None,
                links=profile.get("links") if contact_ok else None,
                contact_visible=contact_ok,
                experience_years=exp_years,
                education=profile.get("education") or [],
                top_skills=all_skills[:6],
                matched_skills=mr.get("matched_skills") or [],
                missing_skills=mr.get("missing_skills") or [],
                ats_score=round(resume.get("ats_score") or 0.0),
                match_score=round(mr["match_score"]),
                raw_match_score=round(mr["match_score"], 1),
                fit_label=mr["fit_label"],
                is_shortlisted=bool(mr.get("is_shortlisted", False)),
            )
        )

    return candidates


@router.post("/{job_id}/candidates/{resume_id}/shortlist")
def toggle_shortlist_candidate(
    job_id: int,
    resume_id: int,
    current_user: dict = Depends(require_roles(UserRole.RECRUITER, UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    """Shortlist or unshortlist a candidate for a job (FR-8.3)."""
    job = db["jobs"].find_one({"job_id": job_id})
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")
    if current_user["role"] == UserRole.RECRUITER.value and job["recruiter_id"] != current_user["user_id"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    mr = db["match_results"].find_one({"job_id": job_id, "resume_id": resume_id})
    if not mr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate match not found.")
    new_val = not bool(mr.get("is_shortlisted", False))
    db["match_results"].update_one({"match_id": mr["match_id"]}, {"$set": {"is_shortlisted": new_val}})
    record_audit_log(
        db,
        action="CANDIDATE_SHORTLIST",
        user_id=current_user["user_id"],
        resource=f"job:{job_id}:resume:{resume_id}",
        details=f"shortlisted={new_val}",
    )
    return {"match_id": mr["match_id"], "is_shortlisted": new_val}
