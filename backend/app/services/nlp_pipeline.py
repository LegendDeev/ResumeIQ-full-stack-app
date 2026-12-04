"""8-step NLP pipeline: preprocessing, section/entity parsing, skill normalization, and embeddings."""

import math
import re
from typing import Any
from sklearn.feature_extraction.text import HashingVectorizer
from app.config import get_settings

# Optional spaCy model (falls back gracefully to blank/regex if en_core_web_sm is absent)
try:
    import spacy
    try:
        _SPACY_NLP = spacy.load("en_core_web_sm")
    except Exception:
        _SPACY_NLP = spacy.blank("en")
except Exception:  # pragma: no cover
    _SPACY_NLP = None

_EMBEDDER = HashingVectorizer(
    n_features=384,
    ngram_range=(1, 2),
    alternate_sign=False,
    norm="l2",
    lowercase=True,
)
_SBERT_MODEL = None


SECTION_PATTERNS = {
    "summary": re.compile(r"^(?:professional\s+)?(?:summary|objective|profile|about\s+me)\b", re.I),
    "education": re.compile(r"^(?:education|academic\s+background|qualifications)\b", re.I),
    "experience": re.compile(r"^(?:work\s+experience|experience|employment|internships?|career\s+history)\b", re.I),
    "projects": re.compile(r"^(?:projects?|academic\s+projects?|personal\s+projects?)\b", re.I),
    "skills": re.compile(r"^(?:technical\s+skills|skills|core\s+competencies|technologies)\b", re.I),
    "certifications": re.compile(r"^(?:certifications?|certificates?|licenses?|achievements?)\b", re.I),
}

PROTECTED_ATTR_LINE_RE = re.compile(
    r"^\s*(?:gender|sex|age|date\s+of\s+birth|dob|religion|marital\s+status|nationality|caste|father'?s\s+name)\s*[:\-]",
    re.I,
)

DEGREE_LEVELS = [
    (4, re.compile(r"\b(?:ph\.?\s*d|doctorate|d\.phil)\b", re.I)),
    (3, re.compile(r"\b(?:m\.?\s*tech|m\.?\s*e\.?|m\.?\s*sc|m\.?\s*s\.?|m\.?\s*c\.?\s*a|m\.?\s*b\.?\s*a|master'?s?|post\s*graduate)\b", re.I)),
    (2, re.compile(r"\b(?:b\.?\s*tech|b\.?\s*e\.?|b\.?\s*sc|b\.?\s*s\.?|b\.?\s*c\.?\s*a|b\.?\s*a\.?|bachelor'?s?|undergraduate)\b", re.I)),
    (1, re.compile(r"\b(?:diploma|associate\s+degree|polytechnic)\b", re.I)),
]


def degree_label_to_level(text: str | None) -> int:
    """Map degree text to ordinal level: 0=None, 1=Diploma, 2=Bachelor, 3=Master, 4=PhD."""
    if not text:
        return 0
    for level, pattern in DEGREE_LEVELS:
        if pattern.search(text):
            return level
    if "any" in text.lower():
        return 0
    return 0


def strip_protected_attributes(text: str) -> str:
    """Remove protected attributes (gender, age, religion, nationality, marital status) per Section 5.9 & 8.3."""
    kept = [line for line in text.splitlines() if not PROTECTED_ATTR_LINE_RE.match(line)]
    return "\n".join(kept)


def detect_sections(raw_text: str) -> dict[str, list[str]]:
    """Split resume text into standard sections (FR-3.2)."""
    sections: dict[str, list[str]] = {
        "header": [],
        "summary": [],
        "education": [],
        "experience": [],
        "projects": [],
        "skills": [],
        "certifications": [],
    }
    current = "header"
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        clean_heading = re.sub(r"[:\-–|]+$", "", stripped).strip()
        matched_section = None
        if len(clean_heading.split()) <= 5:
            for sec_name, pat in SECTION_PATTERNS.items():
                if pat.match(clean_heading):
                    matched_section = sec_name
                    break
        if matched_section:
            current = matched_section
        else:
            sections[current].append(stripped)
    return sections


def extract_contact_details(raw_text: str, sections: dict[str, list[str]]) -> dict[str, Any]:
    """Extract name, email, phone, LinkedIn, and GitHub links (FR-3.3)."""
    email_match = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", raw_text)
    phone_match = re.search(r"(?:\+?\d{1,3}[\s\-]?)?(?:\(?\d{3,5}\)?[\s\-]?)?\d{3,5}[\s\-]?\d{4,5}", raw_text)
    linkedin_match = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_\-%]+", raw_text, re.I)
    github_match = re.search(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_\-]+", raw_text, re.I)

    name = ""
    candidate_lines = sections.get("header") or raw_text.splitlines()[:6]
    for line in candidate_lines:
        clean = line.strip()
        if not clean or "@" in clean or "http" in clean.lower() or "linkedin" in clean.lower() or "github" in clean.lower():
            continue
        if re.search(r"\d{5,}", clean):
            continue
        if len(clean.split()) in (2, 3, 4) and len(clean) <= 50:
            name = clean
            break
    if not name and _SPACY_NLP is not None and _SPACY_NLP.has_pipe("ner"):
        doc = _SPACY_NLP(raw_text[:500])
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                name = ent.text.strip()
                break

    links = {}
    if linkedin_match:
        links["linkedin"] = linkedin_match.group(0)
    if github_match:
        links["github"] = github_match.group(0)

    return {
        "name": name or "Candidate",
        "email": email_match.group(0) if email_match else "",
        "phone": phone_match.group(0).strip() if phone_match else "",
        "links": links,
    }


def extract_education(sections: dict[str, list[str]], raw_text: str) -> tuple[list[dict[str, Any]], int]:
    """Extract degree, institution, year, CGPA, and highest degree ordinal level (FR-3.4)."""
    lines = sections.get("education") or []
    entries: list[dict[str, Any]] = []
    highest_level = degree_label_to_level(raw_text)

    for line in lines:
        lvl = degree_label_to_level(line)
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", line)
        cgpa_match = re.search(r"(?:cgpa|gpa)\s*[:\-]?\s*(\d+(?:\.\d+)?)", line, re.I)
        pct_match = re.search(r"(\d{2}(?:\.\d+)?)\s*%", line)
        if lvl > 0 or year_match or cgpa_match or "university" in line.lower() or "institute" in line.lower() or "college" in line.lower():
            entry: dict[str, Any] = {"degree": line[:100]}
            if year_match:
                entry["year"] = int(year_match.group(1))
            if cgpa_match:
                entry["cgpa"] = float(cgpa_match.group(1))
            elif pct_match:
                entry["percentage"] = float(pct_match.group(1))
            entries.append(entry)
            highest_level = max(highest_level, lvl)

    if not entries and highest_level > 0:
        for line in raw_text.splitlines():
            if degree_label_to_level(line) == highest_level:
                entries.append({"degree": line.strip()[:100]})
                break

    return entries[:5], highest_level


def extract_experience(sections: dict[str, list[str]], raw_text: str) -> tuple[list[dict[str, Any]], float]:
    """Extract experience items and estimate total years of experience (FR-3.5)."""
    exp_lines = sections.get("experience") or []
    entries: list[dict[str, Any]] = []

    # Check explicit mention e.g. "3.5 years of experience" or "2+ years"
    explicit_years = 0.0
    for match in re.finditer(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp)?", raw_text, re.I):
        val = float(match.group(1))
        if 0 < val <= 40:
            explicit_years = max(explicit_years, val)

    # Calculate span from year ranges in experience section (e.g., 2021 - 2024 or 2022 - Present)
    total_span = 0.0
    current_year = 2026
    exp_text = "\n".join(exp_lines) if exp_lines else raw_text
    range_matches = re.findall(
        r"\b(20\d{2}|19\d{2})\s*(?:-|–|to)\s*(20\d{2}|19\d{2}|present|current|now)\b",
        exp_text,
        re.I,
    )
    for start_str, end_str in range_matches:
        start_y = int(start_str)
        end_y = current_year if end_str.lower() in ("present", "current", "now") else int(end_str)
        if 1980 <= start_y <= end_y <= current_year + 1:
            total_span += max(0.5, float(end_y - start_y))

    for line in exp_lines:
        if any(k in line.lower() for k in ("engineer", "developer", "analyst", "scientist", "intern", "manager", "lead", "consultant", "inc", "ltd", "labs", "tech", "20")):
            if len(entries) < 8 and not line.startswith(("-", "•", "*")):
                entries.append({"summary": line[:140]})

    computed_years = round(max(explicit_years, min(total_span, 35.0)), 1)
    return entries, computed_years


def extract_projects_and_certs(sections: dict[str, list[str]]) -> tuple[list[dict[str, str]], list[str]]:
    """Extract project titles/descriptions and certifications (FR-3.7)."""
    projects: list[dict[str, str]] = []
    for line in (sections.get("projects") or [])[:8]:
        clean = line.lstrip("-•* ").strip()
        if clean:
            parts = clean.split(":", 1)
            if len(parts) == 2:
                projects.append({"title": parts[0].strip(), "description": parts[1].strip()})
            else:
                projects.append({"title": clean[:80], "description": clean})

    certs = [line.lstrip("-•* ").strip() for line in (sections.get("certifications") or [])[:10] if line.strip()]
    return projects, certs


def _compile_skill_pattern(term: str) -> re.Pattern:
    escaped = re.escape(term.strip())
    # Use non-alphanumeric boundaries so tokens like C++, Node.js, JS, ML match reliably
    return re.compile(rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_])", re.I)


def extract_and_normalize_skills(
    text: str,
    taxonomy_skills: list[dict[str, Any]],
) -> tuple[list[str], dict[str, int], list[dict[str, Any]]]:
    """Match and normalize skills against the DB skill taxonomy (FR-3.6, TC-06)."""
    found_skills: list[str] = []
    found_records: list[dict[str, Any]] = []
    coverage: dict[str, int] = {}
    seen_names: set[str] = set()

    for sk in taxonomy_skills:
        canonical = sk["skill_name"]
        aliases_raw = sk.get("aliases") or ""
        terms = [canonical] + [a.strip() for a in aliases_raw.split(",") if a.strip()]
        matched = any(_compile_skill_pattern(t).search(text) for t in terms)
        if matched and canonical not in seen_names:
            seen_names.add(canonical)
            found_skills.append(canonical)
            cat = sk.get("category") or "Other"
            coverage[cat] = coverage.get(cat, 0) + 1
            found_records.append(sk)

    return found_skills, coverage, found_records


def compute_text_embedding(text: str) -> list[float]:
    """Generate normalized dense vector embedding using SBERT (if enabled) or local CPU HashingVectorizer."""
    cleaned = strip_protected_attributes(text or "").strip()
    if not cleaned:
        return [0.0] * 384

    settings = get_settings()
    if settings.enable_sbert:
        global _SBERT_MODEL
        try:
            if _SBERT_MODEL is None:
                from sentence_transformers import SentenceTransformer
                _SBERT_MODEL = SentenceTransformer(settings.sbert_model_name, device="cpu")
            vec = _SBERT_MODEL.encode(cleaned, normalize_embeddings=True)
            return [float(x) for x in vec.tolist()]
        except Exception:
            pass

    vec = _EMBEDDER.transform([cleaned]).toarray()[0]
    return [round(float(x), 6) for x in vec.tolist()]


def cosine_similarity_vectors(vec_a: list[float] | None, vec_b: list[float] | None) -> float:
    """Compute cosine similarity rescaled to [0, 1] (Section 5.9)."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    raw_cos = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, raw_cos))


def parse_resume_text(raw_text: str, taxonomy_skills: list[dict[str, Any]]) -> dict[str, Any]:
    """Run full NLP extraction on raw resume text."""
    fair_text = strip_protected_attributes(raw_text)
    sections = detect_sections(fair_text)
    contact = extract_contact_details(fair_text, sections)
    education, highest_degree_level = extract_education(sections, fair_text)
    experience, experience_years = extract_experience(sections, fair_text)
    projects, certifications = extract_projects_and_certs(sections)
    skills, skill_coverage, matched_skill_rows = extract_and_normalize_skills(fair_text, taxonomy_skills)

    # Enrich embedding input with canonical skills for stronger semantic overlap
    embedding_input = f"{fair_text}\nSkills: {' '.join(skills)}"
    embedding = compute_text_embedding(embedding_input)

    profile = {
        "name": contact["name"],
        "email": contact["email"],
        "phone": contact["phone"],
        "links": contact["links"],
        "education": education,
        "highest_degree_level": highest_degree_level,
        "experience": experience,
        "experience_years": experience_years,
        "projects": projects,
        "certifications": certifications,
        "skills": skills,
        "sections_present": [k for k, v in sections.items() if k != "header" and len(v) > 0],
    }

    return {
        "profile": profile,
        "skill_coverage": skill_coverage,
        "matched_skill_rows": matched_skill_rows,
        "embedding": embedding,
        "sections": sections,
    }
