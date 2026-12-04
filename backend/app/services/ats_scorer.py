"""ATS scoring engine implementing Appendix A rubric and FR-4.1..FR-4.5."""

import re
from typing import Any
from app.services.taxonomy import TARGET_ROLE_KEYWORDS

ACTION_VERBS = {
    "achieved", "architected", "automated", "built", "created", "delivered",
    "designed", "developed", "engineered", "enhanced", "evaluated", "executed",
    "implemented", "improved", "increased", "launched", "led", "migrated",
    "optimized", "reduced", "resolved", "scaled", "spearheaded", "trained",
}

WEAK_PHRASES = [
    "responsible for", "worked on", "helped with", "duties included", "assisted in",
]


def interpret_ats_score(score: float) -> str:
    """Return Appendix A score label."""
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Good"
    if score >= 50:
        return "Fair"
    return "Needs work"


def compute_ats_analysis(
    raw_text: str,
    profile: dict[str, Any],
    page_count: int = 1,
    has_tables_or_multicol: bool = False,
    image_heavy_pages: int = 0,
    target_role: str | None = None,
    rubric_weights: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Compute 0-100 ATS score, component breakdown, formatting issues, missing keywords, and suggestions."""
    weights = rubric_weights or {"format": 25, "keywords": 35, "content": 25, "completeness": 15}
    sections_present = set(profile.get("sections_present") or [])
    skills = profile.get("skills") or []
    exp_years = float(profile.get("experience_years") or 0.0)
    links = profile.get("links") or {}
    education = profile.get("education") or []
    projects = profile.get("projects") or []

    formatting_issues: list[str] = []
    suggestions: list[str] = []

    # 1. Format & Structure (0..100% of component weight)
    format_pct = 100.0
    if has_tables_or_multicol:
        format_pct -= 20.0
        formatting_issues.append("Multi-column layout or tables detected; some ATS parsers may misread columns.")
        suggestions.append("Switch to a clean single-column layout without nested tables.")
    if image_heavy_pages > 0:
        format_pct -= 20.0
        formatting_issues.append("Image-based pages detected; ensure text is selectable rather than embedded in images.")
    max_pages = 1 if exp_years < 5 else 2
    if page_count > max_pages:
        format_pct -= 15.0
        formatting_issues.append(f"Resume is {page_count} pages; recommended length is {max_pages} page(s) for {exp_years:.1f} years experience.")
        suggestions.append(f"Trim older or redundant bullets to fit within {max_pages} page(s).")
    if len(sections_present) < 3:
        format_pct -= 20.0
        formatting_issues.append("Standard section headings (Summary, Education, Experience, Skills) are missing or unclear.")
        suggestions.append("Use standard section headings: Summary, Education, Experience, Projects, and Skills.")
    format_pct = max(20.0, min(100.0, format_pct))

    # 2. Keywords & Skills (0..100% of component weight)
    skill_count = len(skills)
    base_kw_pct = min(100.0, (skill_count / 10.0) * 75.0 + (25.0 if skill_count >= 5 else 5.0))
    missing_target_keywords: list[str] = []
    if target_role and target_role in TARGET_ROLE_KEYWORDS:
        target_kws = TARGET_ROLE_KEYWORDS[target_role]
        skill_lower = {s.lower() for s in skills}
        missing_target_keywords = [kw for kw in target_kws if kw.lower() not in skill_lower]
        coverage_ratio = (len(target_kws) - len(missing_target_keywords)) / max(1, len(target_kws))
        keywords_pct = round(0.45 * base_kw_pct + 0.55 * (coverage_ratio * 100.0), 1)
        if missing_target_keywords:
            suggestions.append(
                f"Missing keywords for {target_role}: {', '.join(missing_target_keywords[:5])}."
            )
    else:
        keywords_pct = round(base_kw_pct, 1)
        if skill_count < 6:
            suggestions.append("List more concrete technical and domain skills in a dedicated Skills section.")

    # 3. Content Quality (0..100% of component weight)
    lower_text = raw_text.lower()
    words = re.findall(r"\b[a-z]+\b", lower_text)
    used_action_verbs = [v for v in ACTION_VERBS if v in words]
    quant_matches = re.findall(r"\b\d+(?:\.\d+)?%|\$\d+|\b\d+\s*(?:users|clients|ms|x|hours|days|projects)\b", lower_text)
    weak_found = [p for p in WEAK_PHRASES if p in lower_text]

    content_pct = 35.0
    content_pct += min(25.0, len(used_action_verbs) * 5.0)
    content_pct += min(25.0, len(quant_matches) * 8.0)
    if "summary" in sections_present:
        content_pct += 15.0
    else:
        suggestions.append("Add a concise 2-3 line Professional Summary at the top of your resume.")
    if len(quant_matches) < 2:
        suggestions.append("Add measurable achievements (e.g., 'Improved accuracy by 12%') to experience and project descriptions.")
    if weak_found:
        content_pct -= min(15.0, len(weak_found) * 5.0)
        suggestions.append(f"Replace passive phrases ({', '.join(weak_found[:2])}) with strong action verbs.")
    content_pct = max(15.0, min(100.0, content_pct))

    # 4. Completeness (0..100% of component weight)
    comp_checks = [
        bool(profile.get("name") and profile.get("email")),
        bool(profile.get("phone")),
        bool(education),
        bool(profile.get("experience") or projects),
        bool(skills),
        bool(links.get("linkedin") or links.get("github")),
    ]
    completeness_pct = round((sum(1 for c in comp_checks if c) / len(comp_checks)) * 100.0, 1)
    if not (links.get("linkedin") or links.get("github")):
        suggestions.append("Include links to your LinkedIn profile or GitHub portfolio.")
    if not education:
        suggestions.append("Add an Education section with degree, institution, and graduation year.")

    # Weighted sum out of 100 (BR-6 retains 1 decimal place internally)
    total_w = sum(weights.values()) or 100
    raw_score = round(
        (
            format_pct * weights["format"]
            + keywords_pct * weights["keywords"]
            + content_pct * weights["content"]
            + completeness_pct * weights["completeness"]
        )
        / total_w,
        1,
    )

    return {
        "ats_score_raw": raw_score,
        "ats_score": round(raw_score),
        "ats_label": interpret_ats_score(raw_score),
        "breakdown": {
            "format": round(format_pct),
            "keywords": round(keywords_pct),
            "content": round(content_pct),
            "completeness": round(completeness_pct),
        },
        "formatting_issues": formatting_issues,
        "missing_target_keywords": missing_target_keywords,
        "suggestions": suggestions[:8],
    }
