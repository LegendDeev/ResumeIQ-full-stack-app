"""Domain enums and UTC timestamp helper for MongoDB documents."""

import enum
from datetime import datetime, timezone


def utcnow() -> datetime:
    """Return naive UTC datetime for consistent BSON storage and comparison."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class UserRole(str, enum.Enum):
    """Supported RBAC user roles (Section 2.3 & Section 6.1)."""

    JOB_SEEKER = "JOB_SEEKER"
    RECRUITER = "RECRUITER"
    ADMIN = "ADMIN"
