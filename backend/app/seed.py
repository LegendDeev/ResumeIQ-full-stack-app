"""MongoDB initialization, index creation, and seed data (Section 2.6)."""

from datetime import timedelta
from pymongo.database import Database
from app.database import ensure_indexes, next_sequence
from app.models import UserRole, utcnow
from app.security import hash_password
from app.services.nlp_pipeline import compute_text_embedding
from app.services.taxonomy import SEED_SKILLS


SEED_JOBS = [
    {
        "title": "Junior Data Scientist",
        "company": "InsightLabs",
        "location": "Noida",
        "job_type": "Full-time",
        "min_exp": 1.0,
        "education_req": "B.Tech",
        "description": (
            "We are looking for a Junior Data Scientist to build predictive machine learning models, "
            "write production SQL queries, analyze datasets using Python and Pandas, and deploy containerized "
            "pipelines with Docker and scikit-learn."
        ),
        "skills": [
            ("Python", True),
            ("SQL", True),
            ("Machine Learning", True),
            ("Docker", False),
            ("Pandas", False),
            ("Statistics", False),
        ],
    },
    {
        "title": "ML Engineer Intern",
        "company": "NeuraTech",
        "location": "Gurugram",
        "job_type": "Internship",
        "min_exp": 0.0,
        "education_req": "B.Tech",
        "description": (
            "Join our AI research team to fine-tune NLP models, build text embeddings, and deploy deep learning "
            "services using Python, PyTorch, Natural Language Processing, and AWS."
        ),
        "skills": [
            ("Python", True),
            ("Natural Language Processing", True),
            ("PyTorch", True),
            ("AWS", False),
            ("Machine Learning", False),
        ],
    },
    {
        "title": "Data Analyst",
        "company": "FinServe",
        "location": "Delhi NCR",
        "job_type": "Full-time",
        "min_exp": 0.5,
        "education_req": "Bachelor",
        "description": (
            "Analyze financial KPIs, build interactive dashboards in Tableau and Power BI, automate reporting "
            "in Excel, and query PostgreSQL databases using SQL."
        ),
        "skills": [
            ("SQL", True),
            ("Excel", True),
            ("Tableau", True),
            ("Power BI", False),
            ("Data Analysis", False),
        ],
    },
    {
        "title": "Backend Python Developer",
        "company": "CloudScale Systems",
        "location": "Bengaluru",
        "job_type": "Full-time",
        "min_exp": 2.0,
        "education_req": "B.Tech",
        "description": (
            "Design high-throughput REST APIs using FastAPI and Python, manage relational schemas in PostgreSQL, "
            "cache results in Redis, and containerize services with Docker on Linux."
        ),
        "skills": [
            ("Python", True),
            ("FastAPI", True),
            ("PostgreSQL", True),
            ("REST API", True),
            ("Redis", False),
            ("Docker", False),
        ],
    },
    {
        "title": "Full Stack Software Engineer",
        "company": "WebCraft Studio",
        "location": "Remote",
        "job_type": "Full-time",
        "min_exp": 1.0,
        "education_req": "Bachelor",
        "description": (
            "Build responsive single-page web applications with React, TypeScript, HTML, and CSS, backed by "
            "Node.js or FastAPI REST services, PostgreSQL, and Git CI/CD workflows."
        ),
        "skills": [
            ("React", True),
            ("JavaScript", True),
            ("HTML", True),
            ("CSS", True),
            ("TypeScript", False),
            ("Git", False),
            ("SQL", False),
        ],
    },
    {
        "title": "DevOps & Cloud Engineer",
        "company": "InfraPulse",
        "location": "Hyderabad",
        "job_type": "Full-time",
        "min_exp": 2.0,
        "education_req": "B.Tech",
        "description": (
            "Automate CI/CD pipelines using GitHub Actions, manage Docker and Kubernetes clusters on AWS, "
            "configure Nginx reverse proxies, and write Linux automation scripts."
        ),
        "skills": [
            ("Docker", True),
            ("Kubernetes", True),
            ("AWS", True),
            ("Linux", True),
            ("CI/CD", False),
            ("Nginx", False),
        ],
    },
]


def seed_database(db: Database) -> None:
    """Create indexes and populate initial taxonomy, settings, demo users, and seed jobs idempotently."""
    ensure_indexes(db)

    # 1. System settings
    if not db["system_settings"].find_one({"_id": 1}):
        db["system_settings"].insert_one(
            {
                "_id": 1,
                "matching_weights": {"skill": 0.45, "semantic": 0.30, "experience": 0.15, "education": 0.10},
                "ats_rubric_weights": {"format": 25, "keywords": 35, "content": 25, "completeness": 15},
                "updated_at": utcnow(),
            }
        )

    # 2. Skill taxonomy
    existing_skills = {s["skill_name"]: s for s in db["skills"].find({})}
    for name, category, aliases in SEED_SKILLS:
        if name not in existing_skills:
            doc = {
                "skill_id": next_sequence(db, "skills"),
                "skill_name": name,
                "category": category,
                "aliases": aliases,
            }
            db["skills"].insert_one(doc)
            existing_skills[name] = doc

    # 3. Demo users (Admin, Recruiter, Job Seeker)
    if not db["users"].find_one({"email": "admin@resumeiq.com"}):
        db["users"].insert_one(
            {
                "user_id": next_sequence(db, "users"),
                "full_name": "System Administrator",
                "email": "admin@resumeiq.com",
                "password_hash": hash_password("Admin@1234"),
                "role": UserRole.ADMIN.value,
                "company": None,
                "is_active": True,
                "failed_login_attempts": 0,
                "locked_until": None,
                "opt_in_recruiter": False,
                "consent_contact_sharing": False,
                "consent_storage": True,
                "created_at": utcnow(),
            }
        )

    recruiter = db["users"].find_one({"email": "recruiter@resumeiq.com"})
    if not recruiter:
        recruiter = {
            "user_id": next_sequence(db, "users"),
            "full_name": "Priya Nair",
            "email": "recruiter@resumeiq.com",
            "password_hash": hash_password("Recruiter@1234"),
            "role": UserRole.RECRUITER.value,
            "company": "InsightLabs",
            "is_active": True,
            "failed_login_attempts": 0,
            "locked_until": None,
            "opt_in_recruiter": False,
            "consent_contact_sharing": False,
            "consent_storage": True,
            "created_at": utcnow(),
        }
        db["users"].insert_one(recruiter)

    if not db["users"].find_one({"email": "anika@resumeiq.com"}):
        db["users"].insert_one(
            {
                "user_id": next_sequence(db, "users"),
                "full_name": "Anika Sharma",
                "email": "anika@resumeiq.com",
                "password_hash": hash_password("Seeker@1234"),
                "role": UserRole.JOB_SEEKER.value,
                "company": None,
                "is_active": True,
                "failed_login_attempts": 0,
                "locked_until": None,
                "opt_in_recruiter": True,
                "consent_contact_sharing": True,
                "consent_storage": True,
                "created_at": utcnow(),
            }
        )

    # 4. Seed job postings if collection is empty
    if db["jobs"].count_documents({}) == 0:
        now = utcnow()
        for job_data in SEED_JOBS:
            skill_names = [s[0] for s in job_data["skills"]]
            emb = compute_text_embedding(
                f"{job_data['title']} {job_data['description']} {' '.join(skill_names)}"
            )
            job_skills_embedded = []
            for sk_name, is_mand in job_data["skills"]:
                sk_obj = existing_skills.get(sk_name)
                if sk_obj:
                    job_skills_embedded.append(
                        {
                            "skill_id": sk_obj["skill_id"],
                            "skill_name": sk_obj["skill_name"],
                            "category": sk_obj["category"],
                            "is_mandatory": is_mand,
                            "weight": 2.0 if is_mand else 1.0,
                        }
                    )

            db["jobs"].insert_one(
                {
                    "job_id": next_sequence(db, "jobs"),
                    "recruiter_id": recruiter["user_id"],
                    "title": job_data["title"],
                    "company": job_data["company"],
                    "location": job_data["location"],
                    "job_type": job_data["job_type"],
                    "min_exp": job_data["min_exp"],
                    "education_req": job_data["education_req"],
                    "description": job_data["description"],
                    "is_active": True,
                    "embedding_json": emb,
                    "skills": job_skills_embedded,
                    "posted_at": now,
                    "expires_at": now + timedelta(days=60),
                }
            )
