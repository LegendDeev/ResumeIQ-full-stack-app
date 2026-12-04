"""White-box basis path tests for compute_match_score (SRS Section 10.4.1 - 10.4.4, V(G)=7)."""

from app.services.matching_engine import (
    MatchJobInput,
    MatchResumeInput,
    MatchSkillInput,
    compute_match_score,
)


def _unit_vec():
    return [1.0, 0.0, 0.0]


def _vec_for_cos(cos_target: float):
    import math
    return [cos_target, math.sqrt(max(0.0, 1.0 - cos_target * cos_target)), 0.0]


def test_path_p1_no_job_skills():
    """P1: 1-2-5-7-8-9-10-12-13-17 -> Job has no skills; E=0.5; min_exp=0; degree OK -> 40."""
    resume = MatchResumeInput(skills={"Python"}, vec=_unit_vec(), exp=2.0, degree=2)
    job = MatchJobInput(skills=[], vec=_vec_for_cos(0.5), min_exp=0.0, degree=2)
    assert compute_match_score(resume, job) == 40.0


def test_path_p2_one_skill_not_in_resume():
    """P2: 1-2-3-2-5-6-8-9-10-12-13-17 -> One job skill (SQL) not in resume; E=0.5; min_exp=0; degree OK -> 40."""
    resume = MatchResumeInput(skills={"Python"}, vec=_unit_vec(), exp=2.0, degree=2)
    job = MatchJobInput(
        skills=[MatchSkillInput(name="SQL", weight=2.0)],
        vec=_vec_for_cos(0.5),
        min_exp=0.0,
        degree=2,
    )
    assert compute_match_score(resume, job) == 40.0


def test_path_p3_one_skill_matched():
    """P3: 1-2-3-4-2-5-6-8-9-10-12-13-17 -> Python matched (w=2); E=0.8; min_exp=0; degree OK -> 94."""
    resume = MatchResumeInput(skills={"Python"}, vec=_unit_vec(), exp=2.0, degree=2)
    job = MatchJobInput(
        skills=[MatchSkillInput(name="Python", weight=2.0)],
        vec=_vec_for_cos(0.8),
        min_exp=0.0,
        degree=2,
    )
    assert compute_match_score(resume, job) == 94.0


def test_path_p4_partial_experience():
    """P4: 1-2-3-4-2-5-6-8-9-11-12-13-17 -> min_exp=2, resume exp=1 (X=0.5) -> 86.5."""
    resume = MatchResumeInput(skills={"Python"}, vec=_unit_vec(), exp=1.0, degree=2)
    job = MatchJobInput(
        skills=[MatchSkillInput(name="Python", weight=2.0)],
        vec=_vec_for_cos(0.8),
        min_exp=2.0,
        degree=2,
    )
    assert compute_match_score(resume, job) == 86.5


def test_path_p5_degree_one_level_below():
    """P5: 1-2-3-4-2-5-6-8-9-10-12-14-15-17 -> degree one level below (D=0.5) -> 89."""
    resume = MatchResumeInput(skills={"Python"}, vec=_unit_vec(), exp=2.0, degree=1)
    job = MatchJobInput(
        skills=[MatchSkillInput(name="Python", weight=2.0)],
        vec=_vec_for_cos(0.8),
        min_exp=0.0,
        degree=2,
    )
    assert compute_match_score(resume, job) == 89.0


def test_path_p6_degree_two_levels_below():
    """P6: 1-2-3-4-2-5-6-8-9-10-12-14-16-17 -> degree two levels below (D=0) -> 84."""
    resume = MatchResumeInput(skills={"Python"}, vec=_unit_vec(), exp=2.0, degree=0)
    job = MatchJobInput(
        skills=[MatchSkillInput(name="Python", weight=2.0)],
        vec=_vec_for_cos(0.8),
        min_exp=0.0,
        degree=2,
    )
    assert compute_match_score(resume, job) == 84.0


def test_path_p7_multiple_skills_partial_match():
    """P7: 1-2-3-2-3-4-2-5-6-8-9-10-12-13-17 -> Java, Python (w=1 each); only Python matched; E=0.6 -> 65.5."""
    resume = MatchResumeInput(skills={"Python"}, vec=_unit_vec(), exp=2.0, degree=2)
    job = MatchJobInput(
        skills=[MatchSkillInput(name="Java", weight=1.0), MatchSkillInput(name="Python", weight=1.0)],
        vec=_vec_for_cos(0.6),
        min_exp=0.0,
        degree=2,
    )
    assert compute_match_score(resume, job) == 65.5
