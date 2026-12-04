"""Pydantic request and response schemas."""

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator
from app.models import UserRole


# ---------------- Auth & User Schemas ----------------

class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    role: UserRole = UserRole.JOB_SEEKER
    company: Optional[str] = Field(None, max_length=150)
    consent_storage: bool = True

    @field_validator("role")
    @classmethod
    def prevent_admin_self_register(cls, v: UserRole) -> UserRole:
        if v == UserRole.ADMIN:
            raise ValueError("Self-registration as Administrator is not permitted.")
        return v


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    token: str
    new_password: str


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=100)
    company: Optional[str] = Field(None, max_length=150)
    opt_in_recruiter: Optional[bool] = None
    consent_contact_sharing: Optional[bool] = None


class UserResponse(BaseModel):
    user_id: int
    full_name: str
    email: EmailStr
    role: UserRole
    company: Optional[str] = None
    is_active: bool
    opt_in_recruiter: bool
    consent_contact_sharing: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse


# ---------------- Resume & Analysis Schemas ----------------

class ResumeSummaryItem(BaseModel):
    resume_id: int
    file_name: str
    file_size: int
    target_role: Optional[str] = None
    experience_level: Optional[str] = None
    preferred_location: Optional[str] = None
    ats_score: Optional[float] = None
    ats_score_display: Optional[int] = None
    status: str
    error_message: Optional[str] = None
    uploaded_at: datetime


class ResumeProfileEditRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    links: Optional[dict[str, str]] = None
    education: Optional[list[dict[str, Any]]] = None
    experience: Optional[list[dict[str, Any]]] = None
    experience_years: Optional[float] = None
    projects: Optional[list[dict[str, Any]]] = None
    certifications: Optional[list[str]] = None
    skills: Optional[list[str]] = None
    target_role: Optional[str] = None


class MatchPreviewItem(BaseModel):
    job_id: int
    title: str
    company: Optional[str] = None
    location: Optional[str] = None
    job_type: Optional[str] = None
    score: int
    raw_score: float
    fit_label: str
    skill_gap_warning: bool = False
    matched_skills: list[str]
    missing_skills: list[str]
    breakdown: Optional[dict[str, float]] = None


class ResumeAnalysisResponse(BaseModel):
    """Matches Appendix B sample JSON structure plus UI dashboard metadata."""

    resume_id: int
    file_name: str
    status: str
    error_message: Optional[str] = None
    target_role: Optional[str] = None
    ats_score: int
    ats_score_raw: float
    ats_label: str
    breakdown: dict[str, int]
    profile: dict[str, Any]
    skill_coverage: dict[str, int]
    formatting_issues: list[str]
    missing_target_keywords: list[str]
    suggestions: list[str]
    matches: list[MatchPreviewItem]
    uploaded_at: datetime


# ---------------- Job Schemas ----------------

class JobSkillInput(BaseModel):
    skill_name: str
    is_mandatory: bool = True


class JobCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=150)
    company: str = Field(..., min_length=1, max_length=150)
    description: str = Field(..., min_length=10)
    min_exp: float = Field(0.0, ge=0.0, le=50.0)
    education_req: str = Field("Bachelor", max_length=80)
    location: str = Field("Remote", max_length=120)
    job_type: str = Field("Full-time", max_length=50)
    skills: list[JobSkillInput] = Field(default_factory=list)


class JobUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=150)
    company: Optional[str] = Field(None, min_length=1, max_length=150)
    description: Optional[str] = Field(None, min_length=10)
    min_exp: Optional[float] = Field(None, ge=0.0, le=50.0)
    education_req: Optional[str] = Field(None, max_length=80)
    location: Optional[str] = Field(None, max_length=120)
    job_type: Optional[str] = Field(None, max_length=50)
    is_active: Optional[bool] = None
    skills: Optional[list[JobSkillInput]] = None


class JobSkillResponse(BaseModel):
    skill_id: int
    skill_name: str
    category: str
    is_mandatory: bool
    weight: float


class JobResponse(BaseModel):
    job_id: int
    recruiter_id: int
    title: str
    company: str
    description: str
    min_exp: float
    education_req: Optional[str] = None
    location: Optional[str] = None
    job_type: str
    is_active: bool
    posted_at: datetime
    expires_at: datetime
    skills: list[JobSkillResponse] = Field(default_factory=list)


class ExtractSkillsRequest(BaseModel):
    description: str = Field(..., min_length=5)


# ---------------- Match & Skill Gap Schemas ----------------

class MissingSkillDetail(BaseModel):
    skill_name: str
    category: str
    is_mandatory: bool
    weight: float
    learning_resources: list[str]


class JobMatchDetailResponse(BaseModel):
    match_id: Optional[int] = None
    job_id: int
    title: str
    company: str
    location: Optional[str] = None
    job_type: str
    min_exp: float
    education_req: Optional[str] = None
    description: str
    score: int
    raw_score: float
    fit_label: str
    skill_gap_warning: bool
    components: dict[str, float]
    matched_skills: list[str]
    missing_skills: list[str]
    skill_gap_details: list[MissingSkillDetail]
    is_bookmarked: bool = False
    posted_at: datetime


class PaginatedJobMatchesResponse(BaseModel):
    total: int
    page: int
    page_size: int
    resume_id: int
    items: list[JobMatchDetailResponse]


# ---------------- Recruiter Candidate Schemas ----------------

class RankedCandidateItem(BaseModel):
    match_id: int
    resume_id: int
    candidate_id: int
    candidate_label: str
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    links: Optional[dict[str, str]] = None
    contact_visible: bool
    experience_years: float
    education: list[dict[str, Any]]
    top_skills: list[str]
    matched_skills: list[str]
    missing_skills: list[str]
    ats_score: int
    match_score: int
    raw_match_score: float
    fit_label: str
    is_shortlisted: bool


# ---------------- Admin Schemas ----------------

class SkillTaxonomyCreate(BaseModel):
    skill_name: str = Field(..., min_length=1, max_length=80)
    category: str = Field("Programming", max_length=50)
    aliases: str = ""


class SkillTaxonomyUpdate(BaseModel):
    skill_name: Optional[str] = Field(None, min_length=1, max_length=80)
    category: Optional[str] = Field(None, max_length=50)
    aliases: Optional[str] = None


class SkillMergeRequest(BaseModel):
    source_skill_id: int
    target_skill_id: int


class MatchingWeightsUpdate(BaseModel):
    skill: float = Field(..., ge=0.0, le=1.0)
    semantic: float = Field(..., ge=0.0, le=1.0)
    experience: float = Field(..., ge=0.0, le=1.0)
    education: float = Field(..., ge=0.0, le=1.0)

    @field_validator("education")
    @classmethod
    def check_sum_to_one(cls, v: float, info) -> float:
        data = info.data
        total = data.get("skill", 0) + data.get("semantic", 0) + data.get("experience", 0) + v
        if abs(total - 1.0) > 1e-4:
            raise ValueError("Matching weights must sum to 1.0 (BR-3).")
        return v


class AtsRubricUpdate(BaseModel):
    format: int = Field(..., ge=0, le=100)
    keywords: int = Field(..., ge=0, le=100)
    content: int = Field(..., ge=0, le=100)
    completeness: int = Field(..., ge=0, le=100)

    @field_validator("completeness")
    @classmethod
    def check_sum_to_hundred(cls, v: int, info) -> int:
        data = info.data
        total = data.get("format", 0) + data.get("keywords", 0) + data.get("content", 0) + v
        if total != 100:
            raise ValueError("ATS rubric weights must sum to 100.")
        return v
