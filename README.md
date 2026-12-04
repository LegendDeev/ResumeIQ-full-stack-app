# ResumeIQ — AI-Based Resume Analyzer and Job Matcher

Full-stack implementation of the **AI-Based Resume Analyzer and Job Matcher** built according to `SRS_AI_Resume_Analyzer_and_Job_Matcher (1).pdf` (v1.1), backed by **MongoDB Atlas**.

## Architecture & Tech Stack
- **Frontend (`frontend/`)**: React 18, Vite, Tailwind CSS, Chart.js (`react-chartjs-2`), Lucide Icons.
- **Backend (`backend/`)**: Python 3.10+, FastAPI, PyMongo, PyJWT, bcrypt (cost 12), AES-256-GCM file encryption at rest, ReportLab PDF export.
- **Database (`MongoDB`)**: MongoDB Atlas (`resumeiq` database) with collections `users`, `resumes`, `skills`, `jobs`, `match_results`, `password_reset_tokens`, `system_settings`, `audit_logs`, and `counters`.
- **Document & NLP Layer (`backend/app/services/`)**: `PyMuPDF`, `pdfplumber`, `python-docx`, `pytesseract` OCR fallback, `spaCy`, `scikit-learn` embeddings (with optional `Sentence-Transformers` SBERT support).
- **Deployment (`docker-compose.yml`, `nginx/`)**: MongoDB Atlas, Redis, Celery worker, FastAPI, React, Nginx reverse proxy.

## Local Quick Start

### 1. Configure Environment & Initialize MongoDB
Copy `backend/.env.example` to `backend/.env` and set your `MONGODB_URI` and `JWT_SECRET_KEY`, then run:
```bash
cd backend
.venv/bin/python3 init_db.py
```

### 2. Run Backend
```bash
cd backend
.venv/bin/uvicorn app.main:app --reload --port 8000
```
API docs (OpenAPI/Swagger) are available at `http://127.0.0.1:8000/docs`.

### 3. Run Frontend
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173`.

### 4. Demo Accounts (Seeded Automatically)
- **Job Seeker:** `anika@resumeiq.com` / `Seeker@1234`
- **Recruiter:** `recruiter@resumeiq.com` / `Recruiter@1234`
- **Administrator:** `admin@resumeiq.com` / `Admin@1234`

## Running Tests
```bash
cd backend
.venv/bin/pytest -v
```
