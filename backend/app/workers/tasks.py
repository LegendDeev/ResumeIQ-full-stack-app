"""Resume processing and matching task pipeline backed by MongoDB (NFR-R2 retry support)."""

import logging
from pymongo.database import Database
from app.database import get_database, next_sequence
from app.models import utcnow
from app.security import decrypt_bytes
from app.services.ats_scorer import compute_ats_analysis
from app.services.matching_engine import evaluate_resume_against_job
from app.services.nlp_pipeline import compute_text_embedding, parse_resume_text
from app.services.parser import FileValidationError, validate_and_extract_resume
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _load_taxonomy(db: Database) -> list[dict]:
    return [
        {
            "skill_id": s["skill_id"],
            "skill_name": s["skill_name"],
            "category": s["category"],
            "aliases": s.get("aliases") or "",
        }
        for s in db["skills"].find({})
    ]


def compute_matches_for_resume(db: Database, resume: dict) -> list[dict]:
    """Compute and persist MatchResult documents for a parsed resume against all active jobs."""
    settings_row = db["system_settings"].find_one({"_id": 1})
    weights = (
        settings_row["matching_weights"]
        if settings_row
        else {"skill": 0.45, "semantic": 0.30, "experience": 0.15, "education": 0.10}
    )

    now = utcnow()
    active_jobs = list(db["jobs"].find({"is_active": True, "expires_at": {"$gt": now}}))

    profile = resume.get("parsed_json") or {}
    resume_emb = resume.get("embedding_json") or []

    existing_map = {
        mr["job_id"]: (bool(mr.get("is_bookmarked", False)), bool(mr.get("is_shortlisted", False)))
        for mr in db["match_results"].find({"resume_id": resume["resume_id"]})
    }
    db["match_results"].delete_many({"resume_id": resume["resume_id"]})

    docs_to_insert: list[dict] = []
    for job in active_jobs:
        job_skills_data = job.get("skills") or []
        job_emb = job.get("embedding_json")
        if not job_emb:
            sk_names = [s["skill_name"] for s in job_skills_data]
            job_emb = compute_text_embedding(f"{job['title']} {job['description']} {' '.join(sk_names)}")
            db["jobs"].update_one({"job_id": job["job_id"]}, {"$set": {"embedding_json": job_emb}})

        result = evaluate_resume_against_job(
            resume_profile=profile,
            resume_embedding=resume_emb,
            job_skills=job_skills_data,
            job_embedding=job_emb,
            job_min_exp=float(job.get("min_exp", 0.0)),
            job_education_req=job.get("education_req"),
            weights=weights,
        )

        bookmarked, shortlisted = existing_map.get(job["job_id"], (False, False))
        docs_to_insert.append(
            {
                "match_id": next_sequence(db, "match_results"),
                "resume_id": resume["resume_id"],
                "job_id": job["job_id"],
                "match_score": result["match_score"],
                "skill_score": result["skill_score"],
                "semantic_score": result["semantic_score"],
                "experience_score": result["experience_score"],
                "education_score": result["education_score"],
                "fit_label": result["fit_label"],
                "skill_gap_warning": result["skill_gap_warning"],
                "matched_skills": result["matched_skills"],
                "missing_skills": result["missing_skills"],
                "is_bookmarked": bookmarked,
                "is_shortlisted": shortlisted,
                "created_at": now,
            }
        )

    if docs_to_insert:
        db["match_results"].insert_many(docs_to_insert)
    return docs_to_insert


def process_resume_pipeline(resume_id: int, db: Database | None = None) -> None:
    """Decrypt file, extract text (with OCR fallback), run NLP & ATS scoring, and compute job matches."""
    database = db if db is not None else get_database()
    try:
        resume = database["resumes"].find_one({"resume_id": resume_id})
        if not resume:
            return
        database["resumes"].update_one({"resume_id": resume_id}, {"$set": {"status": "processing"}})

        with open(resume["file_path"], "rb") as f:
            encrypted_bytes = f.read()
        raw_bytes = decrypt_bytes(encrypted_bytes)

        extracted = validate_and_extract_resume(resume["file_name"], raw_bytes)
        taxonomy = _load_taxonomy(database)
        parsed = parse_resume_text(extracted.raw_text, taxonomy)

        settings_row = database["system_settings"].find_one({"_id": 1})
        rubric_weights = settings_row.get("ats_rubric_weights") if settings_row else None

        ats = compute_ats_analysis(
            raw_text=extracted.raw_text,
            profile=parsed["profile"],
            page_count=extracted.page_count,
            has_tables_or_multicol=extracted.has_tables_or_multicol,
            image_heavy_pages=extracted.image_heavy_pages,
            target_role=resume.get("target_role"),
            rubric_weights=rubric_weights,
        )

        profile = parsed["profile"]
        profile["skill_coverage"] = parsed["skill_coverage"]
        profile["page_count"] = extracted.page_count
        profile["used_ocr"] = extracted.used_ocr

        resume_skills_docs = [
            {
                "skill_id": sk_row["skill_id"],
                "skill_name": sk_row["skill_name"],
                "category": sk_row["category"],
                "proficiency": "Proficient",
                "years_exp": profile.get("experience_years", 0.0),
            }
            for sk_row in parsed["matched_skill_rows"]
        ]

        database["resumes"].update_one(
            {"resume_id": resume_id},
            {
                "$set": {
                    "raw_text": extracted.raw_text,
                    "parsed_json": profile,
                    "embedding_json": parsed["embedding"],
                    "ats_score": ats["ats_score_raw"],
                    "ats_breakdown": ats["breakdown"],
                    "suggestions": ats["suggestions"],
                    "formatting_issues": ats["formatting_issues"],
                    "missing_target_keywords": ats["missing_target_keywords"],
                    "resume_skills": resume_skills_docs,
                    "status": "completed",
                    "error_message": None,
                }
            },
        )
        updated_resume = database["resumes"].find_one({"resume_id": resume_id})
        if updated_resume:
            compute_matches_for_resume(database, updated_resume)
    except FileValidationError as exc:
        logger.warning("Resume %s validation failed: %s", resume_id, exc)
        database["resumes"].update_one(
            {"resume_id": resume_id},
            {"$set": {"status": "failed", "error_message": str(exc)}},
        )
    except Exception:
        logger.exception("Resume %s processing error", resume_id)
        database["resumes"].update_one(
            {"resume_id": resume_id},
            {
                "$set": {
                    "status": "failed",
                    "error_message": "Resume processing failed due to an unexpected error.",
                }
            },
        )
        raise


@celery_app.task(bind=True, max_retries=3, default_retry_delay=5)
def process_resume_task(self, resume_id: int) -> None:
    """Celery task with up to 3 retries on transient NLP worker failure (NFR-R2)."""
    try:
        process_resume_pipeline(resume_id)
    except Exception as exc:
        raise self.retry(exc=exc)
