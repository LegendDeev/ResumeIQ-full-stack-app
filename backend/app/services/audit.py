"""Audit logging service backed by MongoDB (NFR-S7, FR-9.4, Section 6.2 & 8.4)."""

from typing import Optional
from pymongo.database import Database
from app.database import next_sequence
from app.models import utcnow


def record_audit_log(
    db: Database,
    action: str,
    status: str = "SUCCESS",
    user_id: Optional[int] = None,
    resource: Optional[str] = None,
    correlation_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    details: Optional[str] = None,
) -> None:
    """Persist a security/system audit event without storing resume content or passwords."""
    db["audit_logs"].insert_one(
        {
            "log_id": next_sequence(db, "audit_logs"),
            "user_id": user_id,
            "action": action,
            "resource": resource,
            "status": status,
            "correlation_id": correlation_id,
            "ip_address": ip_address,
            "details": details[:500] if details else None,
            "created_at": utcnow(),
        }
    )
