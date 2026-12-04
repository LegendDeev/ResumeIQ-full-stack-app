"""Administrator endpoints backed by MongoDB: users, taxonomy, weights/rubric, CSV import, stats, and logs."""

import csv
import io
from datetime import timedelta
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.database import get_db, next_sequence
from app.deps import require_roles
from app.models import UserRole, utcnow
from app.schemas import (
    AtsRubricUpdate,
    MatchingWeightsUpdate,
    SkillMergeRequest,
    SkillTaxonomyCreate,
    SkillTaxonomyUpdate,
    UserResponse,
)
from app.services.audit import record_audit_log
from app.services.nlp_pipeline import compute_text_embedding, extract_and_normalize_skills

router = APIRouter(
    prefix="/admin",
    tags=["Administration"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)


class AdminUserPatch(BaseModel):
    is_active: bool


def _to_user_response(u: dict) -> UserResponse:
    return UserResponse(
        user_id=u["user_id"],
        full_name=u["full_name"],
        email=u["email"],
        role=UserRole(u["role"]),
        company=u.get("company"),
        is_active=bool(u.get("is_active", True)),
        opt_in_recruiter=bool(u.get("opt_in_recruiter", False)),
        consent_contact_sharing=bool(u.get("consent_contact_sharing", False)),
        created_at=u["created_at"],
    )


@router.get("/users", response_model=list[UserResponse])
def list_users(db: Database = Depends(get_db)):
    """View all registered user accounts (FR-9.1)."""
    users = list(db["users"].find({}).sort("created_at", DESCENDING))
    return [_to_user_response(u) for u in users]


@router.patch("/users/{user_id}", response_model=UserResponse)
def toggle_user_active(
    user_id: int,
    payload: AdminUserPatch,
    admin_user: dict = Depends(require_roles(UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    """Activate or deactivate a user account (FR-9.1)."""
    user = db["users"].find_one({"user_id": user_id})
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user["user_id"] == admin_user["user_id"] and not payload.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own admin account.")
    db["users"].update_one({"user_id": user_id}, {"$set": {"is_active": payload.is_active}})
    updated = db["users"].find_one({"user_id": user_id})
    record_audit_log(
        db,
        action="ADMIN_USER_STATUS",
        user_id=admin_user["user_id"],
        resource=f"user:{user_id}",
        details=f"is_active={payload.is_active}",
    )
    return _to_user_response(updated)


@router.delete("/users/{user_id}")
def delete_user_account(
    user_id: int,
    admin_user: dict = Depends(require_roles(UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    """Delete a user account and stored resume files (FR-9.1)."""
    user = db["users"].find_one({"user_id": user_id})
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user["user_id"] == admin_user["user_id"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete your own admin account.")
    resumes = list(db["resumes"].find({"user_id": user_id}))
    resume_ids = [r["resume_id"] for r in resumes]
    for r in resumes:
        Path(r["file_path"]).unlink(missing_ok=True)
    if resume_ids:
        db["match_results"].delete_many({"resume_id": {"$in": resume_ids}})
    db["resumes"].delete_many({"user_id": user_id})
    db["jobs"].delete_many({"recruiter_id": user_id})
    db["users"].delete_one({"user_id": user_id})
    record_audit_log(db, action="ADMIN_USER_DELETE", user_id=admin_user["user_id"], resource=f"user:{user_id}")
    return {"message": "User deleted."}


@router.get("/skills")
def list_skills(db: Database = Depends(get_db)):
    """List all skills and aliases in the taxonomy (FR-9.2)."""
    skills = list(db["skills"].find({}).sort([("category", ASCENDING), ("skill_name", ASCENDING)]))
    return [
        {
            "skill_id": s["skill_id"],
            "skill_name": s["skill_name"],
            "category": s["category"],
            "aliases": s.get("aliases") or "",
        }
        for s in skills
    ]


@router.post("/skills", status_code=status.HTTP_201_CREATED)
def add_skill(payload: SkillTaxonomyCreate, db: Database = Depends(get_db)):
    """Add a new skill to the taxonomy (FR-9.2)."""
    clean_name = payload.skill_name.strip()
    if any(s["skill_name"].lower() == clean_name.lower() for s in db["skills"].find({}, {"skill_name": 1})):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Skill already exists.")
    doc = {
        "skill_id": next_sequence(db, "skills"),
        "skill_name": clean_name,
        "category": payload.category.strip(),
        "aliases": payload.aliases.strip(),
    }
    db["skills"].insert_one(doc)
    return {
        "skill_id": doc["skill_id"],
        "skill_name": doc["skill_name"],
        "category": doc["category"],
        "aliases": doc["aliases"],
    }


@router.put("/skills/{skill_id}")
def update_skill(skill_id: int, payload: SkillTaxonomyUpdate, db: Database = Depends(get_db)):
    """Edit skill name, category, or aliases (FR-9.2)."""
    sk = db["skills"].find_one({"skill_id": skill_id})
    if not sk:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found.")
    updates: dict = {}
    if payload.skill_name is not None:
        updates["skill_name"] = payload.skill_name.strip()
    if payload.category is not None:
        updates["category"] = payload.category.strip()
    if payload.aliases is not None:
        updates["aliases"] = payload.aliases.strip()
    if updates:
        db["skills"].update_one({"skill_id": skill_id}, {"$set": updates})
    updated = db["skills"].find_one({"skill_id": skill_id})
    return {
        "skill_id": updated["skill_id"],
        "skill_name": updated["skill_name"],
        "category": updated["category"],
        "aliases": updated.get("aliases") or "",
    }


@router.post("/skills/merge")
def merge_skills(payload: SkillMergeRequest, db: Database = Depends(get_db)):
    """Merge source skill into target skill, preserving aliases and job/resume references (FR-9.2)."""
    if payload.source_skill_id == payload.target_skill_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Source and target skill must differ.")
    src = db["skills"].find_one({"skill_id": payload.source_skill_id})
    tgt = db["skills"].find_one({"skill_id": payload.target_skill_id})
    if not src or not tgt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Skill not found.")

    existing_aliases = {a.strip() for a in (tgt.get("aliases") or "").split(",") if a.strip()}
    existing_aliases.add(src["skill_name"])
    for a in (src.get("aliases") or "").split(","):
        if a.strip():
            existing_aliases.add(a.strip())
    merged_aliases = ",".join(sorted(existing_aliases))

    db["skills"].update_one({"skill_id": tgt["skill_id"]}, {"$set": {"aliases": merged_aliases}})

    # Update embedded skill lists in jobs
    for job in db["jobs"].find({"skills.skill_id": src["skill_id"]}):
        new_skills = []
        seen_ids: set[int] = set()
        for js in job.get("skills") or []:
            if js["skill_id"] == src["skill_id"]:
                if tgt["skill_id"] not in seen_ids:
                    seen_ids.add(tgt["skill_id"])
                    new_skills.append(
                        {
                            "skill_id": tgt["skill_id"],
                            "skill_name": tgt["skill_name"],
                            "category": tgt["category"],
                            "is_mandatory": js["is_mandatory"],
                            "weight": js["weight"],
                        }
                    )
            else:
                if js["skill_id"] not in seen_ids:
                    seen_ids.add(js["skill_id"])
                    new_skills.append(js)
        db["jobs"].update_one({"job_id": job["job_id"]}, {"$set": {"skills": new_skills}})

    db["skills"].delete_one({"skill_id": src["skill_id"]})
    return {"message": f"Merged '{src['skill_name']}' into '{tgt['skill_name']}'.", "target_aliases": merged_aliases}


@router.get("/settings")
def get_system_settings(db: Database = Depends(get_db)):
    """Get configurable matching weights and ATS rubric weights (FR-9.3)."""
    row = db["system_settings"].find_one({"_id": 1})
    if not row:
        row = {
            "_id": 1,
            "matching_weights": {"skill": 0.45, "semantic": 0.30, "experience": 0.15, "education": 0.10},
            "ats_rubric_weights": {"format": 25, "keywords": 35, "content": 25, "completeness": 15},
            "updated_at": utcnow(),
        }
        db["system_settings"].insert_one(row)
    return {
        "matching_weights": row["matching_weights"],
        "ats_rubric_weights": row["ats_rubric_weights"],
        "updated_at": row["updated_at"],
    }


@router.put("/settings/weights")
def update_matching_weights(
    payload: MatchingWeightsUpdate,
    admin_user: dict = Depends(require_roles(UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    """Update matching weights summing to 1.0; applies to new computations (FR-9.3, BR-3)."""
    weights = payload.model_dump()
    db["system_settings"].update_one(
        {"_id": 1},
        {"$set": {"matching_weights": weights, "updated_at": utcnow()}},
        upsert=True,
    )
    record_audit_log(db, action="ADMIN_WEIGHTS_UPDATE", user_id=admin_user["user_id"], details=str(weights))
    return {"matching_weights": weights}


@router.put("/settings/rubric")
def update_ats_rubric(
    payload: AtsRubricUpdate,
    admin_user: dict = Depends(require_roles(UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    """Update ATS rubric weights summing to 100 (FR-9.3)."""
    rubric = payload.model_dump()
    db["system_settings"].update_one(
        {"_id": 1},
        {"$set": {"ats_rubric_weights": rubric, "updated_at": utcnow()}},
        upsert=True,
    )
    record_audit_log(db, action="ADMIN_RUBRIC_UPDATE", user_id=admin_user["user_id"], details=str(rubric))
    return {"ats_rubric_weights": rubric}


@router.post("/jobs/import")
async def import_jobs_csv(
    file: UploadFile = File(...),
    admin_user: dict = Depends(require_roles(UserRole.ADMIN)),
    db: Database = Depends(get_db),
):
    """Import job postings from a CSV file (FR-5.4)."""
    raw = (await file.read()).decode("utf-8", errors="ignore")
    reader = csv.DictReader(io.StringIO(raw))
    taxonomy = [
        {"skill_id": s["skill_id"], "skill_name": s["skill_name"], "category": s["category"], "aliases": s.get("aliases") or ""}
        for s in db["skills"].find({})
    ]
    imported = 0
    now = utcnow()
    for row in reader:
        title = (row.get("title") or "").strip()
        company = (row.get("company") or "").strip()
        desc = (row.get("description") or "").strip()
        if not title or not company or not desc:
            continue
        _, _, skill_recs = extract_and_normalize_skills(f"{title} {desc}", taxonomy)
        sk_names = [r["skill_name"] for r in skill_recs]
        job_doc = {
            "job_id": next_sequence(db, "jobs"),
            "recruiter_id": admin_user["user_id"],
            "title": title,
            "company": company,
            "description": desc,
            "min_exp": float(row.get("min_exp") or 0.0),
            "education_req": (row.get("education_req") or "Bachelor").strip(),
            "location": (row.get("location") or "Remote").strip(),
            "job_type": (row.get("job_type") or "Full-time").strip(),
            "is_active": True,
            "embedding_json": compute_text_embedding(f"{title} {desc} {' '.join(sk_names)}"),
            "skills": [
                {
                    "skill_id": r["skill_id"],
                    "skill_name": r["skill_name"],
                    "category": r["category"],
                    "is_mandatory": True,
                    "weight": 2.0,
                }
                for r in skill_recs
            ],
            "posted_at": now,
            "expires_at": now + timedelta(days=60),
        }
        db["jobs"].insert_one(job_doc)
        imported += 1

    record_audit_log(db, action="ADMIN_JOBS_IMPORT", user_id=admin_user["user_id"], details=f"imported={imported}")
    return {"imported_count": imported}


@router.get("/stats")
def get_usage_stats(db: Database = Depends(get_db)):
    """Return platform usage statistics (FR-9.4)."""
    return {
        "total_users": db["users"].count_documents({}),
        "job_seekers": db["users"].count_documents({"role": UserRole.JOB_SEEKER.value}),
        "recruiters": db["users"].count_documents({"role": UserRole.RECRUITER.value}),
        "total_resumes": db["resumes"].count_documents({}),
        "completed_resumes": db["resumes"].count_documents({"status": "completed"}),
        "active_jobs": db["jobs"].count_documents({"is_active": True}),
        "total_matches": db["match_results"].count_documents({}),
        "taxonomy_skills": db["skills"].count_documents({}),
    }


@router.get("/logs")
def get_audit_logs(limit: int = 100, db: Database = Depends(get_db)):
    """Return recent security and error audit logs (FR-9.4, NFR-S7)."""
    logs = list(db["audit_logs"].find({}).sort("created_at", DESCENDING).limit(min(limit, 500)))
    return [
        {
            "log_id": l["log_id"],
            "user_id": l.get("user_id"),
            "action": l["action"],
            "resource": l.get("resource"),
            "status": l["status"],
            "correlation_id": l.get("correlation_id"),
            "ip_address": l.get("ip_address"),
            "details": l.get("details"),
            "created_at": l["created_at"],
        }
        for l in logs
    ]
