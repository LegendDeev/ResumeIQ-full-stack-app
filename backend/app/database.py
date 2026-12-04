"""MongoDB client, database handle, index setup, and auto-increment ID helper."""

from typing import Optional
import certifi
from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument
from pymongo.database import Database
from app.config import get_settings

_client: Optional[MongoClient] = None


def get_mongo_client() -> MongoClient:
    """Return singleton MongoClient (or mongomock client when USE_MONGOMOCK=true)."""
    global _client
    if _client is not None:
        return _client

    settings = get_settings()
    if settings.use_mongomock:
        import mongomock
        _client = mongomock.MongoClient()
        return _client

    kwargs = {"serverSelectionTimeoutMS": 10000}
    if settings.mongodb_uri.startswith("mongodb+srv://") or "tls=true" in settings.mongodb_uri.lower():
        kwargs["tlsCAFile"] = certifi.where()

    _client = MongoClient(settings.mongodb_uri, **kwargs)
    return _client


def reset_mongo_client() -> None:
    """Close and reset cached client (primarily for tests)."""
    global _client
    if _client is not None:
        _client.close()
        _client = None


def get_database() -> Database:
    """Return the configured MongoDB database."""
    settings = get_settings()
    return get_mongo_client()[settings.mongodb_db_name]


def get_db():
    """FastAPI dependency yielding the MongoDB database instance."""
    yield get_database()


def next_sequence(db: Database, name: str) -> int:
    """Atomically increment and return an integer ID sequence for a collection."""
    doc = db["counters"].find_one_and_update(
        {"_id": name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])


def ensure_indexes(db: Database) -> None:
    """Create MongoDB indexes matching SRS uniqueness & query patterns."""
    db["users"].create_index([("user_id", ASCENDING)], unique=True)
    db["users"].create_index([("email", ASCENDING)], unique=True)

    db["password_reset_tokens"].create_index([("token", ASCENDING)], unique=True)
    db["password_reset_tokens"].create_index([("expires_at", ASCENDING)])

    db["resumes"].create_index([("resume_id", ASCENDING)], unique=True)
    db["resumes"].create_index([("user_id", ASCENDING), ("uploaded_at", DESCENDING)])

    db["skills"].create_index([("skill_id", ASCENDING)], unique=True)
    db["skills"].create_index([("skill_name", ASCENDING)], unique=True)

    db["jobs"].create_index([("job_id", ASCENDING)], unique=True)
    db["jobs"].create_index([("recruiter_id", ASCENDING)])
    db["jobs"].create_index([("is_active", ASCENDING), ("expires_at", ASCENDING)])

    db["match_results"].create_index([("match_id", ASCENDING)], unique=True)
    db["match_results"].create_index([("resume_id", ASCENDING), ("job_id", ASCENDING)])
    db["match_results"].create_index([("job_id", ASCENDING), ("match_score", DESCENDING)])

    db["audit_logs"].create_index([("created_at", DESCENDING)])
