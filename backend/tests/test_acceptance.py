"""Acceptance tests TC-01 through TC-13 from SRS Section 10.1 & performance check NFR-P2."""

import time
from datetime import timedelta
from unittest.mock import patch
from app.database import get_database, next_sequence
from app.models import utcnow
from app.services.nlp_pipeline import compute_text_embedding
from tests.conftest import make_docx_bytes, make_pdf_bytes


def test_tc01_register_and_duplicate_email(client):
    """TC-01: Register with valid details succeeds; duplicate email rejected."""
    payload = {
        "full_name": "Rohan Verma",
        "email": "rohan@example.com",
        "password": "Password1",
        "role": "JOB_SEEKER",
    }
    r1 = client.post("/api/auth/register", json=payload)
    assert r1.status_code == 201
    r2 = client.post("/api/auth/register", json=payload)
    assert r2.status_code == 409


def test_tc02_lockout_after_5_failed_logins(client):
    """TC-02: Login with wrong password 5 times locks account for 15 minutes."""
    for _ in range(4):
        r = client.post("/api/auth/login", json={"email": "anika@resumeiq.com", "password": "WrongPassword1"})
        assert r.status_code == 401
    r5 = client.post("/api/auth/login", json={"email": "anika@resumeiq.com", "password": "WrongPassword1"})
    assert r5.status_code == 423
    # Even valid password is blocked while locked
    r6 = client.post("/api/auth/login", json={"email": "anika@resumeiq.com", "password": "Seeker@1234"})
    assert r6.status_code == 423


def test_tc03_tc04_tc06_tc07_tc11_resume_flow(client):
    """TC-03, TC-04, TC-06, TC-07, TC-11: Upload valid PDF/DOCX, reject .exe, normalize aliases, summary suggestion, PDF report."""
    login = client.post("/api/auth/login", json={"email": "anika@resumeiq.com", "password": "Seeker@1234"})
    hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # TC-04: Reject .exe file
    bad = client.post(
        "/api/resume/upload",
        headers=hdr,
        files={"file": ("malware.exe", b"MZ\x90\x00invalid", "application/octet-stream")},
    )
    assert bad.status_code == 400

    # TC-03, TC-06, TC-07: Resume without Summary containing JS, ML, Postgres
    resume_text = (
        "Anika Sharma\n"
        "anika.s@mail.com\n"
        "+91 9811223344\n"
        "Education\n"
        "B.Tech Computer Science 2025 CGPA: 8.4\n"
        "Experience\n"
        "Data Intern at Labs 2024 - 2025\n"
        "Improved model accuracy by 15% and reduced latency by 30%\n"
        "Skills\n"
        "Python, JS, ML, Postgres, Git\n"
    )
    pdf_bytes = make_pdf_bytes(resume_text)
    t0 = time.perf_counter()
    up = client.post(
        "/api/resume/upload",
        headers=hdr,
        data={"target_role": "Data Scientist"},
        files={"file": ("anika_resume.pdf", pdf_bytes, "application/pdf")},
    )
    elapsed = time.perf_counter() - t0
    assert up.status_code == 201
    assert elapsed < 10.0  # NFR-P1

    rid = up.json()["resume_id"]
    analysis = client.get(f"/api/resume/{rid}/analysis", headers=hdr).json()

    # TC-06: Aliases normalized
    skills = analysis["profile"]["skills"]
    assert "JavaScript" in skills
    assert "Machine Learning" in skills
    assert "PostgreSQL" in skills

    # TC-07: Missing summary suggestion shown
    assert any("summary" in s.lower() for s in analysis["suggestions"])

    # TC-11: Download PDF report
    pdf_resp = client.get(f"/api/resume/{rid}/report/pdf", headers=hdr)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")

    # Also test DOCX upload works cleanly
    docx_bytes = make_docx_bytes(resume_text)
    up_docx = client.post(
        "/api/resume/upload",
        headers=hdr,
        files={"file": ("anika_resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up_docx.status_code == 201


def test_tc05_scanned_pdf_ocr_fallback(client):
    """TC-05: Scanned (image) PDF triggers OCR fallback and creates profile."""
    login = client.post("/api/auth/login", json={"email": "anika@resumeiq.com", "password": "Seeker@1234"})
    hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Build an image-only PDF (blank text layer + embedded PNG image)
    import io
    from PIL import Image
    import fitz

    img = Image.new("RGB", (200, 200), color="white")
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")

    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(20, 20, 180, 180), stream=img_buf.getvalue())
    scanned_pdf_bytes = doc.tobytes()
    doc.close()

    ocr_text = (
        "Anika Sharma\nanika@resumeiq.com\nSummary\nML Engineer\n"
        "Skills\nPython, SQL, PyTorch, Machine Learning\nEducation\nB.Tech CSE 2025\n"
    )
    with patch("app.services.parser.pytesseract") as mock_tess:
        mock_tess.image_to_string.return_value = ocr_text
        up = client.post(
            "/api/resume/upload",
            headers=hdr,
            files={"file": ("scanned.pdf", scanned_pdf_bytes, "application/pdf")},
        )
    assert up.status_code == 201
    analysis = client.get(f"/api/resume/{up.json()['resume_id']}/analysis", headers=hdr).json()
    assert "PyTorch" in analysis["profile"]["skills"]


def test_tc08_recruiter_auto_extract_skills(client):
    """TC-08: Recruiter posts job with description only -> skills auto-suggested/extracted."""
    rec_login = client.post("/api/auth/login", json={"email": "recruiter@resumeiq.com", "password": "Recruiter@1234"})
    hdr = {"Authorization": f"Bearer {rec_login.json()['access_token']}"}

    ext = client.post(
        "/api/jobs/extract-skills",
        headers=hdr,
        json={"description": "Looking for an engineer skilled in Python, FastAPI, PostgreSQL, and Docker."},
    )
    assert ext.status_code == 200
    assert {"Python", "FastAPI", "PostgreSQL", "Docker"}.issubset(set(ext.json()["skill_names"]))

    created = client.post(
        "/api/jobs",
        headers=hdr,
        json={
            "title": "API Engineer",
            "company": "InsightLabs",
            "description": "Build REST API services using Python, FastAPI, PostgreSQL, and Docker.",
            "min_exp": 1,
            "location": "Noida",
        },
    )
    assert created.status_code == 201
    job_sk = {s["skill_name"] for s in created.json()["skills"]}
    assert {"Python", "FastAPI", "PostgreSQL", "Docker"}.issubset(job_sk)


def test_tc09_tc10_matching_1000_jobs_performance_and_skill_gap_order(client):
    """TC-09 & TC-10 & NFR-P2: Matching against 1,000 active jobs completes within 5 s; missing skills ordered by weight."""
    login = client.post("/api/auth/login", json={"email": "anika@resumeiq.com", "password": "Seeker@1234"})
    hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}

    pdf = make_pdf_bytes(
        "Anika Sharma\nanika@resumeiq.com\nSummary\nPython Developer\nSkills\nPython\nEducation\nB.Tech 2025\nExperience\n2 years"
    )
    up = client.post("/api/resume/upload", headers=hdr, files={"file": ("r.pdf", pdf, "application/pdf")})
    assert up.status_code == 201

    # Bulk insert 1,000 active jobs with cached embeddings
    db = get_database()
    recruiter_id = db["jobs"].find_one({})["recruiter_id"]
    py_sk = db["skills"].find_one({"skill_name": "Python"})
    docker_sk = db["skills"].find_one({"skill_name": "Docker"})
    aws_sk = db["skills"].find_one({"skill_name": "AWS"})
    emb = compute_text_embedding("Python Docker AWS backend engineer")
    now = utcnow()

    skills_list = [
        {"skill_id": py_sk["skill_id"], "skill_name": "Python", "category": py_sk["category"], "is_mandatory": True, "weight": 2.0},
        {"skill_id": docker_sk["skill_id"], "skill_name": "Docker", "category": docker_sk["category"], "is_mandatory": True, "weight": 2.0},
        {"skill_id": aws_sk["skill_id"], "skill_name": "AWS", "category": aws_sk["category"], "is_mandatory": False, "weight": 1.0},
    ]

    bulk_jobs = []
    for i in range(1000):
        bulk_jobs.append(
            {
                "job_id": next_sequence(db, "jobs"),
                "recruiter_id": recruiter_id,
                "title": f"Software Engineer {i}",
                "company": "ScaleCorp",
                "description": "Python Docker AWS",
                "min_exp": 1.0,
                "education_req": "B.Tech",
                "location": "Remote",
                "job_type": "Full-time",
                "is_active": True,
                "embedding_json": emb,
                "skills": skills_list,
                "posted_at": now,
                "expires_at": now + timedelta(days=60),
            }
        )
    db["jobs"].insert_many(bulk_jobs)

    t0 = time.perf_counter()
    resp = client.get("/api/jobs/matches", headers=hdr)
    elapsed = time.perf_counter() - t0
    assert resp.status_code == 200
    assert elapsed < 5.0  # NFR-P2: <= 5 seconds for 1,000 active jobs

    body = resp.json()
    assert body["total"] >= 1000
    assert len(body["items"]) == 10  # FR-6.5 top 10 default pagination
    scores = [item["raw_score"] for item in body["items"]]
    assert scores == sorted(scores, reverse=True)

    # TC-10: Missing skills ordered by descending weight (Docker w=2.0 before AWS w=1.0)
    sample_item = next(it for it in body["items"] if "Software Engineer" in it["title"])
    gaps = sample_item["skill_gap_details"]
    assert gaps[0]["skill_name"] == "Docker"
    assert gaps[0]["weight"] >= gaps[1]["weight"]


def test_tc12_and_tc13_privacy_and_rbac(client):
    """TC-12: Recruiter views candidate without consent -> contact hidden; TC-13: Candidate accesses Admin URL -> 403."""
    seeker_login = client.post("/api/auth/login", json={"email": "anika@resumeiq.com", "password": "Seeker@1234"})
    seeker_hdr = {"Authorization": f"Bearer {seeker_login.json()['access_token']}"}

    # TC-13: Candidate accessing Admin URL gets 403
    admin_attempt = client.get("/api/admin/users", headers=seeker_hdr)
    assert admin_attempt.status_code == 403

    # TC-12: Candidate opts in without contact consent -> recruiter sees anonymized label & no email
    client.put("/api/auth/me", headers=seeker_hdr, json={"opt_in_recruiter": True, "consent_contact_sharing": False})
    pdf = make_pdf_bytes(
        "Anika Sharma\nanika@resumeiq.com\nSummary\nData Scientist with experience in machine learning\n"
        "Skills\nPython, SQL, Machine Learning, Pandas\nEducation\nB.Tech Computer Science 2025"
    )
    up = client.post("/api/resume/upload", headers=seeker_hdr, files={"file": ("anika.pdf", pdf, "application/pdf")})
    assert up.status_code == 201

    rec_login = client.post("/api/auth/login", json={"email": "recruiter@resumeiq.com", "password": "Recruiter@1234"})
    rec_hdr = {"Authorization": f"Bearer {rec_login.json()['access_token']}"}
    jobs = client.get("/api/jobs?mine_only=true", headers=rec_hdr).json()
    cands = client.get(f"/api/jobs/{jobs[0]['job_id']}/candidates", headers=rec_hdr).json()
    assert len(cands) == 1
    assert cands[0]["contact_visible"] is False
    assert cands[0]["email"] is None
    assert cands[0]["candidate_label"].startswith("Candidate #")
