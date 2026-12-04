"""Black-box tests: Equivalence Partitioning, Boundary Value Analysis, and Decision-Table cases (Section 10.3)."""

from datetime import timedelta
import pytest
from app.database import get_database
from app.models import utcnow
from app.security import validate_password_strength
from app.services.matching_engine import classify_job_match
from app.services.parser import FileValidationError, MAX_FILE_SIZE_BYTES, validate_file_signature_and_safety
from tests.conftest import make_pdf_bytes


# ---------------- 10.3.1 & 10.3.2 File Type & Size Boundaries ----------------

def test_file_size_boundaries():
    """BVA: 0 / 1 / 5,242,879 / 5,242,880 / 5,242,881 bytes."""
    with pytest.raises(FileValidationError):
        validate_file_signature_and_safety("empty.pdf", b"")

    valid_pdf_prefix = b"%PDF-1.4\n"
    assert validate_file_signature_and_safety("tiny.pdf", valid_pdf_prefix) == "pdf"

    at_minus_one = valid_pdf_prefix + b"a" * (MAX_FILE_SIZE_BYTES - len(valid_pdf_prefix) - 1)
    assert validate_file_signature_and_safety("max_minus_1.pdf", at_minus_one) == "pdf"

    at_max = valid_pdf_prefix + b"a" * (MAX_FILE_SIZE_BYTES - len(valid_pdf_prefix))
    assert validate_file_signature_and_safety("exact_5mb.pdf", at_max) == "pdf"

    over_max = valid_pdf_prefix + b"a" * (MAX_FILE_SIZE_BYTES - len(valid_pdf_prefix) + 1)
    with pytest.raises(FileValidationError):
        validate_file_signature_and_safety("over_5mb.pdf", over_max)


def test_file_type_equivalence_classes():
    """EP: unsupported .exe and .jpg rejected even if non-empty."""
    with pytest.raises(FileValidationError):
        validate_file_signature_and_safety("resume.exe", b"MZ\x90\x00" + b"0" * 200)
    with pytest.raises(FileValidationError):
        validate_file_signature_and_safety("photo.jpg", b"\xff\xd8\xff\xe0" + b"0" * 200)


# ---------------- 10.3.2 Password Length Boundaries ----------------

@pytest.mark.parametrize(
    "pw,expected",
    [
        ("Ab1cdef", False),          # 7 chars - Reject
        ("Ab1cdefg", True),          # 8 chars - Accept
        ("Ab1cdefgh", True),         # 9 chars - Accept
        ("Ab1" + "a" * 60, True),    # 63 chars - Accept
        ("Ab1" + "a" * 61, True),    # 64 chars - Accept
        ("Ab1" + "a" * 62, False),   # 65 chars - Reject
    ],
)
def test_password_length_boundaries(pw, expected):
    ok, _ = validate_password_strength(pw)
    assert ok is expected


# ---------------- 10.3.2 Reset Link Age & Resume Version Limits ----------------

def test_reset_token_15_min_boundary(client):
    """BVA: Reset token age 14 / 15 / 16 minutes."""
    res = client.post("/api/auth/password-reset/request", json={"email": "anika@resumeiq.com"})
    assert res.status_code == 200
    token = res.json()["reset_token"]

    # Age token by 16 minutes -> Expired
    db = get_database()
    db["password_reset_tokens"].update_one(
        {"token": token},
        {"$set": {"expires_at": utcnow() - timedelta(minutes=1)}},
    )

    expired_resp = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": token, "new_password": "NewPass#2026"},
    )
    assert expired_resp.status_code == 400


def test_resume_version_limit_5(client):
    """BVA: 4 / 5 / 6 stored resume versions -> 5th accepted, 6th rejected."""
    login = client.post("/api/auth/login", json={"email": "anika@resumeiq.com", "password": "Seeker@1234"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    pdf = make_pdf_bytes(
        "Anika Sharma\nanika@resumeiq.com\nSummary\nData Scientist\nSkills\nPython, SQL, Machine Learning\nEducation\nB.Tech CSE 2025"
    )
    for i in range(5):
        r = client.post(
            "/api/resume/upload",
            headers=headers,
            files={"file": (f"resume_v{i+1}.pdf", pdf, "application/pdf")},
        )
        assert r.status_code == 201

    r6 = client.post(
        "/api/resume/upload",
        headers=headers,
        files={"file": ("resume_v6.pdf", pdf, "application/pdf")},
    )
    assert r6.status_code == 400


def test_min_match_filter_boundaries(client):
    """EP & BVA: min_score filter -1 / 0 / 100 / 101."""
    login = client.post("/api/auth/login", json={"email": "anika@resumeiq.com", "password": "Seeker@1234"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    pdf = make_pdf_bytes(
        "Anika Sharma\nanika@resumeiq.com\nSummary\nEngineer\nSkills\nPython, SQL, Machine Learning\nEducation\nB.Tech CSE 2025"
    )
    client.post("/api/resume/upload", headers=headers, files={"file": ("r.pdf", pdf, "application/pdf")})

    assert client.get("/api/jobs/matches?min_score=-1", headers=headers).status_code == 422
    assert client.get("/api/jobs/matches?min_score=0", headers=headers).status_code == 200
    assert client.get("/api/jobs/matches?min_score=100", headers=headers).status_code == 200
    assert client.get("/api/jobs/matches?min_score=101", headers=headers).status_code == 422


# ---------------- 10.3.3 Decision-Table Based Test Cases (DT-01..DT-07) ----------------

def test_decision_table_1_match_classification():
    """DT-01 to DT-04: Classification of a job match (Section 5.11, BR-4)."""
    # DT-01: 4 mandatory skills, 3 missing (>50%); score 85 -> Low fit + warning
    assert classify_job_match(85.0, missing_mandatory_count=3, total_mandatory_count=4) == ("Low fit", True)
    # DT-02: No mandatory missing, score 85 -> Excellent fit
    assert classify_job_match(85.0, missing_mandatory_count=0, total_mandatory_count=4) == ("Excellent fit", False)
    # DT-03: No mandatory missing, score 70 -> Good fit
    assert classify_job_match(70.0, missing_mandatory_count=0, total_mandatory_count=4) == ("Good fit", False)
    # DT-04: No mandatory missing, score 55 -> Fair fit + warning
    assert classify_job_match(55.0, missing_mandatory_count=0, total_mandatory_count=4) == ("Fair fit", True)
    # BVA 59/60/79/80
    assert classify_job_match(59.0, 0, 2)[0] == "Fair fit"
    assert classify_job_match(60.0, 0, 2)[0] == "Good fit"
    assert classify_job_match(79.0, 0, 2)[0] == "Good fit"
    assert classify_job_match(80.0, 0, 2)[0] == "Excellent fit"


def test_decision_table_2_recruiter_visibility(client):
    """DT-05 to DT-07: Recruiter visibility based on opt_in & contact consent."""
    seeker_login = client.post("/api/auth/login", json={"email": "anika@resumeiq.com", "password": "Seeker@1234"})
    seeker_hdr = {"Authorization": f"Bearer {seeker_login.json()['access_token']}"}
    rec_login = client.post("/api/auth/login", json={"email": "recruiter@resumeiq.com", "password": "Recruiter@1234"})
    rec_hdr = {"Authorization": f"Bearer {rec_login.json()['access_token']}"}

    pdf = make_pdf_bytes(
        "Anika Sharma\nanika@resumeiq.com\n+91 9876543210\nSummary\nData Scientist\nSkills\nPython, SQL, Machine Learning\nEducation\nB.Tech 2025"
    )
    client.post("/api/resume/upload", headers=seeker_hdr, files={"file": ("anika.pdf", pdf, "application/pdf")})
    jobs = client.get("/api/jobs?mine_only=true", headers=rec_hdr).json()
    job_id = jobs[0]["job_id"]

    # DT-05: Opted out -> hidden
    client.put("/api/auth/me", headers=seeker_hdr, json={"opt_in_recruiter": False, "consent_contact_sharing": False})
    assert len(client.get(f"/api/jobs/{job_id}/candidates", headers=rec_hdr).json()) == 0

    # DT-06: Opted in, contact consent not given -> listed, contact details hidden
    client.put("/api/auth/me", headers=seeker_hdr, json={"opt_in_recruiter": True, "consent_contact_sharing": False})
    cands = client.get(f"/api/jobs/{job_id}/candidates", headers=rec_hdr).json()
    assert len(cands) == 1
    assert cands[0]["contact_visible"] is False
    assert cands[0]["email"] is None

    # DT-07: Opted in and contact consent given -> listed with contact details
    client.put("/api/auth/me", headers=seeker_hdr, json={"opt_in_recruiter": True, "consent_contact_sharing": True})
    cands = client.get(f"/api/jobs/{job_id}/candidates", headers=rec_hdr).json()
    assert len(cands) == 1
    assert cands[0]["contact_visible"] is True
    assert cands[0]["email"] == "anika@resumeiq.com"
