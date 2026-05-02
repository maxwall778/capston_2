from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from backend.db.models import User, Resume, ResumeAnalysis
from backend.core.security import hash_password, verify_password
from typing import Optional


async def get_user_by_user_id(db: AsyncSession, user_id: str):
    result = await db.execute(select(User).where(User.user_id == user_id))
    return result.scalar_one_or_none()


async def get_user_by_email(db: AsyncSession, email: str):
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, user_id: str, email: str, password: str, **extra):
    user = User(
        user_id=user_id,
        email=email,
        hashed_password=hash_password(password),
        **extra,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, user_id: str, password: str):
    user = await get_user_by_user_id(db, user_id)
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


async def create_resume(
    db: AsyncSession,
    user_id: str,
    original_filename: str,
    pdf_s3_key: str,
    target_job: str = None
) -> Resume:
    obj = Resume(
        user_id=user_id,
        original_filename=original_filename,
        pdf_s3_key=pdf_s3_key,
        target_job=target_job,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


async def create_resume_analysis(
    db: AsyncSession,
    resume_id: int,
    result_json: dict,
    result_s3_key: str
) -> ResumeAnalysis:
    obj = ResumeAnalysis(
        resume_id=resume_id,
        result_json=result_json,
        result_s3_key=result_s3_key,
    )
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


async def get_resume(db: AsyncSession, resume_id: int) -> Optional[Resume]:
    result = await db.execute(select(Resume).where(Resume.resume_id == resume_id))
    return result.scalar_one_or_none()


async def upsert_resume_analysis(
    db: AsyncSession,
    resume_id: int,
    result_json: dict,
    result_s3_key: str,
    total_score: int = None,
    resume_score: int = None,
    cover_letter_score: int = None,
    technical_score: int = None,
    passion_score: int = None,
    communication_score: int = None,
    collaboration_score: int = None,
    problem_solving_score: int = None,
) -> ResumeAnalysis:
    result = await db.execute(
        select(ResumeAnalysis).where(ResumeAnalysis.resume_id == resume_id)
    )
    obj = result.scalar_one_or_none()

    score_fields = dict(
        result_json=result_json,
        result_s3_key=result_s3_key,
        total_score=total_score,
        resume_score=resume_score,
        cover_letter_score=cover_letter_score,
        technical_score=technical_score,
        passion_score=passion_score,
        communication_score=communication_score,
        collaboration_score=collaboration_score,
        problem_solving_score=problem_solving_score,
    )

    if obj:
        for k, v in score_fields.items():
            setattr(obj, k, v)
    else:
        obj = ResumeAnalysis(resume_id=resume_id, **score_fields)
        db.add(obj)

    await db.commit()
    await db.refresh(obj)
    return obj


async def get_resume_analysis(db: AsyncSession, resume_id: int) -> Optional[ResumeAnalysis]:
    result = await db.execute(
        select(ResumeAnalysis)
        .where(ResumeAnalysis.resume_id == resume_id)
        .order_by(ResumeAnalysis.created_at.desc())
    )
    return result.scalars().first()


async def get_user_profile(db: AsyncSession, user_id: str) -> dict:
    result = await db.execute(
        select(User.username, User.major, User.grade, User.target_job, User.experience_level)
        .where(User.user_id == user_id)
    )
    user = result.first()

    if not user:
        return {}

    return {
        "username": user.username or "미입력",
        "major": user.major or "미입력",
        "grade": user.grade or "미입력",
        "target_job": user.target_job or "미입력",
        "experience_level": user.experience_level or "미입력",
    }


async def get_dashboard_stats(db: AsyncSession, user_id: str) -> Optional[dict]:
    resume_result = await db.execute(
        select(Resume.resume_id).where(Resume.user_id == user_id)
    )
    resume_ids = [r.resume_id for r in resume_result.all()]

    if not resume_ids:
        return None

    ana_result = await db.execute(
        select(ResumeAnalysis)
        .where(ResumeAnalysis.resume_id.in_(resume_ids))
        .order_by(ResumeAnalysis.created_at.asc())
    )
    analyses = ana_result.scalars().all()

    if not analyses:
        return None

    def safe_avg(values):
        filtered = [v for v in values if v is not None]
        return round(sum(filtered) / len(filtered), 1) if filtered else None

    total_scores = [a.total_score for a in analyses]

    score_improvement = None
    growth_rate = None
    if len(total_scores) >= 2:
        first = next((s for s in total_scores if s is not None), None)
        last = next((s for s in reversed(total_scores) if s is not None), None)
        if first and last:
            score_improvement = last - first
            growth_rate = round(score_improvement / first * 100, 1)

    history = [
        {
            "round": i + 1,
            "total_score": a.total_score,
            "resume_score": a.resume_score,
            "cover_letter_score": a.cover_letter_score,
            "date": a.created_at.strftime("%Y-%m-%d"),
        }
        for i, a in enumerate(analyses)
    ]

    return {
        "avg_document_score": safe_avg(total_scores),
        "avg_interview_score": None,
        "total_count": len(analyses),
        "score_improvement": score_improvement,
        "growth_rate": growth_rate,
        "history": history,
        "competency_avg": {
            "technical":        safe_avg([a.technical_score for a in analyses]),
            "passion":          safe_avg([a.passion_score for a in analyses]),
            "communication":    safe_avg([a.communication_score for a in analyses]),
            "collaboration":    safe_avg([a.collaboration_score for a in analyses]),
            "problem_solving":  safe_avg([a.problem_solving_score for a in analyses]),
        },
    }