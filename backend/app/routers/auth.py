"""Authentication, profile management, password reset, and GDPR/DPDP export/deletion (FR-1.1..FR-1.8)."""

import secrets
from datetime import timedelta
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pymongo.database import Database

from app.config import get_settings
from app.database import get_db, next_sequence
from app.deps import get_current_user
from app.models import UserRole, utcnow
from app.schemas import (
    AuthTokenResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    UserLoginRequest,
    UserProfileUpdate,
    UserRegisterRequest,
    UserResponse,
)
from app.security import (
    create_access_token,
    hash_password,
    validate_password_strength,
    verify_password,
)
from app.services.audit import record_audit_log
from app.services.rate_limiter import rate_limit_dependency

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_user_response(user: dict) -> UserResponse:
    return UserResponse(
        user_id=user["user_id"],
        full_name=user["full_name"],
        email=user["email"],
        role=UserRole(user["role"]),
        company=user.get("company"),
        is_active=bool(user.get("is_active", True)),
        opt_in_recruiter=bool(user.get("opt_in_recruiter", False)),
        consent_contact_sharing=bool(user.get("consent_contact_sharing", False)),
        created_at=user["created_at"],
    )


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_dependency("register", max_requests=20, window_seconds=60))],
)
def register(payload: UserRegisterRequest, request: Request, db: Database = Depends(get_db)):
    """Register a new Job Seeker or Recruiter account (FR-1.1, FR-1.2, FR-1.4)."""
    ok, msg = validate_password_strength(payload.password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    normalized_email = payload.email.strip().lower()
    if db["users"].find_one({"email": normalized_email}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    if not payload.consent_storage:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Consent to process and store account data is required.",
        )

    user_doc = {
        "user_id": next_sequence(db, "users"),
        "full_name": payload.full_name.strip(),
        "email": normalized_email,
        "password_hash": hash_password(payload.password),
        "role": payload.role.value,
        "company": payload.company.strip() if payload.company else None,
        "is_active": True,
        "failed_login_attempts": 0,
        "locked_until": None,
        "opt_in_recruiter": False,
        "consent_contact_sharing": False,
        "consent_storage": payload.consent_storage,
        "created_at": utcnow(),
    }
    db["users"].insert_one(user_doc)

    settings = get_settings()
    token = create_access_token(user_doc["user_id"], user_doc["role"], user_doc["email"])
    record_audit_log(
        db,
        action="USER_REGISTER",
        user_id=user_doc["user_id"],
        resource=f"user:{user_doc['user_id']}",
        ip_address=request.client.host if request.client else None,
    )
    return AuthTokenResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_expire_minutes,
        user=_to_user_response(user_doc),
    )


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    dependencies=[Depends(rate_limit_dependency("login", max_requests=30, window_seconds=60))],
)
def login(payload: UserLoginRequest, request: Request, db: Database = Depends(get_db)):
    """Authenticate user with email and password; lock after 5 consecutive failures (FR-1.3, FR-1.8)."""
    settings = get_settings()
    normalized_email = payload.email.strip().lower()
    user = db["users"].find_one({"email": normalized_email})
    client_ip = request.client.host if request.client else None

    if not user:
        record_audit_log(db, action="LOGIN_FAILED", status="FAILURE", ip_address=client_ip, details="Unknown email")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if not user.get("is_active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account has been deactivated.")

    now = utcnow()
    locked_until = user.get("locked_until")
    if locked_until and locked_until > now:
        remaining = max(1, int((locked_until - now).total_seconds() // 60) + 1)
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=f"Account temporarily locked due to failed login attempts. Try again in {remaining} minute(s).",
        )

    if not verify_password(payload.password, user["password_hash"]):
        attempts = int(user.get("failed_login_attempts", 0)) + 1
        if attempts >= settings.max_failed_logins:
            lock_time = now + timedelta(minutes=settings.lockout_minutes)
            db["users"].update_one(
                {"user_id": user["user_id"]},
                {"$set": {"failed_login_attempts": attempts, "locked_until": lock_time}},
            )
            record_audit_log(
                db,
                action="ACCOUNT_LOCKED",
                status="FAILURE",
                user_id=user["user_id"],
                ip_address=client_ip,
                details="5 consecutive failed login attempts",
            )
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Account locked for {settings.lockout_minutes} minutes after 5 consecutive failed attempts.",
            )
        db["users"].update_one({"user_id": user["user_id"]}, {"$set": {"failed_login_attempts": attempts}})
        record_audit_log(
            db,
            action="LOGIN_FAILED",
            status="FAILURE",
            user_id=user["user_id"],
            ip_address=client_ip,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    db["users"].update_one(
        {"user_id": user["user_id"]},
        {"$set": {"failed_login_attempts": 0, "locked_until": None}},
    )
    token = create_access_token(user["user_id"], user["role"], user["email"])
    record_audit_log(db, action="USER_LOGIN", user_id=user["user_id"], ip_address=client_ip)
    return AuthTokenResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_expire_minutes,
        user=_to_user_response(user),
    )


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, db: Database = Depends(get_db)):
    """Generate a 15-minute password reset token (FR-1.5)."""
    settings = get_settings()
    user = db["users"].find_one({"email": payload.email.strip().lower()})
    if not user:
        return {"message": "If an account exists for that email, a reset link has been generated."}

    token = secrets.token_urlsafe(32)
    db["password_reset_tokens"].insert_one(
        {
            "token_id": next_sequence(db, "password_reset_tokens"),
            "user_id": user["user_id"],
            "token": token,
            "expires_at": utcnow() + timedelta(minutes=settings.reset_token_minutes),
            "used": False,
            "created_at": utcnow(),
        }
    )
    record_audit_log(db, action="PASSWORD_RESET_REQUEST", user_id=user["user_id"])
    return {
        "message": f"Password reset token created (valid for {settings.reset_token_minutes} minutes).",
        "reset_token": token,
    }


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirmRequest, db: Database = Depends(get_db)):
    """Verify reset token expiry (15 min) and update password (FR-1.5)."""
    ok, msg = validate_password_strength(payload.new_password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)

    row = db["password_reset_tokens"].find_one({"token": payload.token})
    if not row or row.get("used") or row["expires_at"] < utcnow():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token is invalid or expired.")

    user = db["users"].find_one({"user_id": row["user_id"]})
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    db["users"].update_one(
        {"user_id": user["user_id"]},
        {
            "$set": {
                "password_hash": hash_password(payload.new_password),
                "failed_login_attempts": 0,
                "locked_until": None,
            }
        },
    )
    db["password_reset_tokens"].update_one({"token": payload.token}, {"$set": {"used": True}})
    record_audit_log(db, action="PASSWORD_RESET_CONFIRM", user_id=user["user_id"])
    return {"message": "Password has been reset successfully."}


@router.get("/me", response_model=UserResponse)
def get_my_profile(current_user: dict = Depends(get_current_user)):
    """Return authenticated user's profile (FR-1.6)."""
    return _to_user_response(current_user)


@router.put("/me", response_model=UserResponse)
def update_my_profile(
    payload: UserProfileUpdate,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Update profile name, company, or recruiter opt-in / contact sharing consent (FR-1.6, FR-8.1, FR-8.4)."""
    updates: dict = {}
    if payload.full_name is not None:
        updates["full_name"] = payload.full_name.strip()
    if payload.company is not None:
        updates["company"] = payload.company.strip()
    if payload.opt_in_recruiter is not None:
        updates["opt_in_recruiter"] = payload.opt_in_recruiter
        if not payload.opt_in_recruiter:
            updates["consent_contact_sharing"] = False
    if payload.consent_contact_sharing is not None:
        updates["consent_contact_sharing"] = payload.consent_contact_sharing
        if payload.consent_contact_sharing:
            updates["opt_in_recruiter"] = True

    if updates:
        db["users"].update_one({"user_id": current_user["user_id"]}, {"$set": updates})
    updated = db["users"].find_one({"user_id": current_user["user_id"]})
    record_audit_log(db, action="PROFILE_UPDATE", user_id=current_user["user_id"])
    return _to_user_response(updated)


@router.get("/me/export")
def export_my_data(current_user: dict = Depends(get_current_user), db: Database = Depends(get_db)):
    """Export all personal and parsed resume data in JSON (Section 8.2 DPDP/GDPR right of access)."""
    resumes = list(db["resumes"].find({"user_id": current_user["user_id"]}))
    return {
        "user": {
            "user_id": current_user["user_id"],
            "full_name": current_user["full_name"],
            "email": current_user["email"],
            "role": current_user["role"],
            "opt_in_recruiter": bool(current_user.get("opt_in_recruiter", False)),
            "consent_contact_sharing": bool(current_user.get("consent_contact_sharing", False)),
            "created_at": current_user["created_at"].isoformat(),
        },
        "resumes": [
            {
                "resume_id": r["resume_id"],
                "file_name": r["file_name"],
                "target_role": r.get("target_role"),
                "ats_score": r.get("ats_score"),
                "parsed_json": r.get("parsed_json"),
                "uploaded_at": r["uploaded_at"].isoformat(),
            }
            for r in resumes
        ],
    }


@router.delete("/me")
def delete_my_account(current_user: dict = Depends(get_current_user), db: Database = Depends(get_db)):
    """Delete user account, resumes, jobs, match results, and encrypted files (FR-1.6, Section 6.2)."""
    uid = current_user["user_id"]
    resumes = list(db["resumes"].find({"user_id": uid}))
    resume_ids = [r["resume_id"] for r in resumes]
    for r in resumes:
        p = Path(r["file_path"])
        if p.exists():
            p.unlink(missing_ok=True)
    if resume_ids:
        db["match_results"].delete_many({"resume_id": {"$in": resume_ids}})
    db["resumes"].delete_many({"user_id": uid})
    db["jobs"].delete_many({"recruiter_id": uid})
    db["users"].delete_one({"user_id": uid})
    record_audit_log(db, action="ACCOUNT_DELETED", user_id=uid, resource=f"user:{uid}")
    return {"message": "Account and all associated resume files deleted."}
