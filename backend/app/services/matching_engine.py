"""Job matching and ranking engine implementing SRS Section 5.9, 5.11, and 10.4.1."""

from dataclasses import dataclass
from typing import Any
from app.services.nlp_pipeline import cosine_similarity_vectors, degree_label_to_level
from app.services.taxonomy import get_learning_suggestions


@dataclass
class MatchSkillInput:
    """Skill specification for white-box testable compute_match_score."""

    name: str
    weight: float = 2.0
    is_mandatory: bool = True
    category: str = "Programming"


@dataclass
class MatchResumeInput:
    """Resume representation for compute_match_score."""

    skills: set[str]
    vec: list[float]
    exp: float
    degree: int  # 0..4


@dataclass
class MatchJobInput:
    """Job representation for compute_match_score."""

    skills: list[MatchSkillInput]
    vec: list[float]
    min_exp: float
    degree: int  # 0..4


def compute_match_score(
    resume: MatchResumeInput,
    job: MatchJobInput,
    weights: dict[str, float] | None = None,
) -> float:
    """
    Core matching algorithm from SRS Section 5.9 & 10.4.1 (Cyclomatic Complexity V(G)=7).

    Returns Final Score (%) = 100 * (w_S * S + w_E * E + w_X * X + w_D * D).
    """
    w = weights or {"skill": 0.45, "semantic": 0.30, "experience": 0.15, "education": 0.10}

    total_w = sum(s.weight for s in job.skills)  # N1
    matched_w = 0.0
    for s in job.skills:  # N2
        if s.name in resume.skills:  # N3
            matched_w += s.weight  # N4

    if total_w > 0:  # N5
        S = matched_w / total_w  # N6
    else:
        S = 0.0  # N7

    E = cosine_similarity_vectors(resume.vec, job.vec)  # N8

    if job.min_exp == 0:  # N9
        X = 1.0  # N10
    else:
        X = min(1.0, resume.exp / job.min_exp)  # N11

    if resume.degree >= job.degree:  # N12
        D = 1.0  # N13
    elif resume.degree == job.degree - 1:  # N14
        D = 0.5  # N15
    else:
        D = 0.0  # N16

    return round(100.0 * (w["skill"] * S + w["semantic"] * E + w["experience"] * X + w["education"] * D), 1)  # N17


def classify_job_match(
    match_score: float,
    missing_mandatory_count: int,
    total_mandatory_count: int,
) -> tuple[str, bool]:
    """
    Implement Decision Table 1 (Section 5.11) and Business Rule BR-4.

    Returns (fit_label, skill_gap_warning).
    """
    # Rule R1 (BR-4): More than 50% of mandatory skills missing -> Low fit regardless of score
    if total_mandatory_count > 0 and (missing_mandatory_count / total_mandatory_count) > 0.5:
        return "Low fit", True
    if match_score >= 80.0:
        return "Excellent fit", False
    if match_score >= 60.0:
        return "Good fit", False
    return "Fair fit", True


def evaluate_resume_against_job(
    resume_profile: dict[str, Any],
    resume_embedding: list[float],
    job_skills: list[dict[str, Any]],
    job_embedding: list[float],
    job_min_exp: float,
    job_education_req: str | None,
    weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Compute full match result including components, fit label, and ordered skill gaps."""
    w = weights or {"skill": 0.45, "semantic": 0.30, "experience": 0.15, "education": 0.10}
    resume_skill_names = {s.lower(): s for s in (resume_profile.get("skills") or [])}
    resume_exp = float(resume_profile.get("experience_years") or 0.0)
    resume_deg = int(resume_profile.get("highest_degree_level") or 0)
    job_deg = degree_label_to_level(job_education_req)

    total_w = sum(float(js["weight"]) for js in job_skills)
    matched_w = 0.0
    matched_skills: list[str] = []
    missing_rows: list[dict[str, Any]] = []
    total_mandatory = 0
    missing_mandatory = 0

    for js in job_skills:
        sk_name = js["skill_name"]
        weight = float(js["weight"])
        is_mand = bool(js["is_mandatory"])
        if is_mand:
            total_mandatory += 1
        if sk_name.lower() in resume_skill_names:
            matched_w += weight
            matched_skills.append(sk_name)
        else:
            if is_mand:
                missing_mandatory += 1
            missing_rows.append(
                {
                    "skill_name": sk_name,
                    "category": js.get("category") or "Programming",
                    "is_mandatory": is_mand,
                    "weight": weight,
                    "learning_resources": get_learning_suggestions(sk_name, js.get("category") or "Programming"),
                }
            )

    # Sort missing skills by descending importance weight (FR-7.1, Section 5.9)
    missing_rows.sort(key=lambda item: (-item["weight"], item["skill_name"]))
    missing_skill_names = [m["skill_name"] for m in missing_rows]

    S = (matched_w / total_w) if total_w > 0 else 0.0
    E = cosine_similarity_vectors(resume_embedding, job_embedding)
    X = 1.0 if job_min_exp == 0 else min(1.0, resume_exp / job_min_exp)
    if resume_deg >= job_deg:
        D = 1.0
    elif resume_deg == job_deg - 1:
        D = 0.5
    else:
        D = 0.0

    raw_score = round(100.0 * (w["skill"] * S + w["semantic"] * E + w["experience"] * X + w["education"] * D), 1)
    fit_label, skill_gap_warning = classify_job_match(raw_score, missing_mandatory, total_mandatory)

    return {
        "match_score": raw_score,
        "match_score_display": round(raw_score),
        "skill_score": round(S, 3),
        "semantic_score": round(E, 3),
        "experience_score": round(X, 3),
        "education_score": round(D, 3),
        "fit_label": fit_label,
        "skill_gap_warning": skill_gap_warning,
        "matched_skills": matched_skills,
        "missing_skills": missing_skill_names,
        "skill_gap_details": missing_rows,
    }
