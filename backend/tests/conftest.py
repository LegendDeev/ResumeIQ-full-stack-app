"""Shared pytest fixtures using isolated mongomock client and temporary upload directory."""

import io
import os
import tempfile
import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas
from docx import Document

_TEST_DIR = tempfile.mkdtemp(prefix="resumeiq_test_")
os.environ["USE_MONGOMOCK"] = "true"
os.environ["MONGODB_DB_NAME"] = "resumeiq_test"
os.environ["UPLOAD_DIR"] = os.path.join(_TEST_DIR, "uploads")
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["USE_CELERY"] = "false"

from app.config import get_settings
get_settings.cache_clear()

from app.database import get_database, reset_mongo_client
from app.main import app
from app.seed import seed_database


@pytest.fixture(autouse=True)
def reset_db():
    """Reset in-memory mongomock database and seed baseline data before each test."""
    reset_mongo_client()
    db = get_database()
    seed_database(db)
    yield
    reset_mongo_client()


@pytest.fixture
def client():
    """Return a FastAPI TestClient."""
    with TestClient(app) as c:
        yield c


def make_pdf_bytes(text: str) -> bytes:
    """Create a real text-layer PDF in memory."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    y = 780
    for line in text.splitlines():
        c.drawString(50, y, line)
        y -= 16
        if y < 50:
            c.showPage()
            y = 780
    c.save()
    return buf.getvalue()


def make_docx_bytes(text: str) -> bytes:
    """Create a real DOCX in memory."""
    buf = io.BytesIO()
    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    doc.save(buf)
    return buf.getvalue()
