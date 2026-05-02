import os
import tempfile
import asyncio
import boto3
import json
from typing import Optional, List
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from backend.db.session import get_db
from backend.db.models import Question, QuestionAnswer, QuestionFeedback, QuestionSession, ResumeAnalysis, Resume
from backend.services.audio_service import analyze_audio, transcribe_audio, count_filler_words
from backend.services.question_gpt_service import generate_question_feedback, generate_questions, generate_session_feedback

router = APIRouter(prefix="/api/v1", tags=["questions"])


# ──────────────────────────────────────────────
# 세션 스키마
# ──────────────────────────────────────────────
class CreateSessionRequest(BaseModel):
    user_id: str
    target_job: str
    question_count: int
    question_types: List[str]
    analysis_id: Optional[int] = None
    pdf_s3_key: Optional[str] = None


# ──────────────────────────────────────────────
# 세션 엔드포인트
# ──────────────────────────────────────────────

#--------------면접 세션 생성 3가지 케이스 -----------------------
#이력서를 업로드했었던 사용자 -> 최근 pdf 자동 불러오기 
#이력서 업로드 x 사용자 -> 세션에서 업로드 
#이력서 없이 세션 생성 
@router.post("/sessions")
async def create_session(
    req: CreateSessionRequest,
    db: AsyncSession = Depends(get_db)
):
    session = QuestionSession(
        user_id=req.user_id,
        analysis_id=req.analysis_id,
        target_job=req.target_job,
        question_count=req.question_count,
        question_types=req.question_types,
        pdf_s3_key=req.pdf_s3_key,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session

#세션 정보 조회
@router.get("/sessions/{session_id}")
async def get_session(session_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(QuestionSession).where(QuestionSession.session_id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session

#사용자의 전체 세션 목록 조회 (최신순)
@router.get("/users/{user_id}/sessions")
async def get_user_sessions(user_id: str, db: AsyncSession = Depends(get_db)):
    
    result = await db.execute(
        select(QuestionSession)
        .where(QuestionSession.user_id == user_id)
        .order_by(QuestionSession.created_at.desc())
    )
    sessions = result.scalars().all()
    return [
        {
            "session_id": s.session_id,
            "target_job": s.target_job,
            "question_count": s.question_count,
            "question_types": s.question_types,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in sessions
    ]


# ──────────────────────────────────────────────
# 질문 엔드포인트
# ──────────────────────────────────────────────

#세션별 질문 생성 
@router.post("/sessions/{session_id}/generate-questions")
async def generate_session_questions(
    session_id: int,
    db: AsyncSession = Depends(get_db)
):
    s_result = await db.execute(
        select(QuestionSession).where(QuestionSession.session_id == session_id)
    )
    session = s_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    resume_text = None

    # ── 케이스 1: analysis_id 있으면 해당 분석 사용, 없으면 최근 분석 자동 조회 ──
    resume_result = await db.execute(
        select(Resume).where(Resume.user_id == session.user_id)
    )
    resume_ids = [r.resume_id for r in resume_result.scalars().all()]

    if session.analysis_id:
        # 명시적으로 지정된 분석 사용
        ana_result = await db.execute(
            select(ResumeAnalysis).where(ResumeAnalysis.analysis_id == session.analysis_id)  # ← 버그 수정
        )
        analysis = ana_result.scalar_one_or_none()
    elif resume_ids:
        # 가장 최근 분석 자동 사용
        ana_result = await db.execute(
            select(ResumeAnalysis)
            .where(ResumeAnalysis.resume_id.in_(resume_ids))
            .order_by(ResumeAnalysis.created_at.desc())
        )
        analysis = ana_result.scalars().first()
    else:
        analysis = None

    if analysis and analysis.result_json:
        rj = analysis.result_json  # ← 버그 수정 (rj 변수 할당)
        resume_summary = rj.get("resume", {}).get("summary", "")
        strengths = "\n".join(rj.get("resume", {}).get("strengths", []))
        missing   = "\n".join(rj.get("resume", {}).get("missing_skills", []))
        resume_text = f"[이력서 요약]\n{resume_summary}\n\n[강점]\n{strengths}\n\n[부족한 역량]\n{missing}"

    # ── 케이스 2: 세션에 PDF S3 키 있음 → 다운로드 후 추출 (분석 없을 때만) ──
    if resume_text is None and session.pdf_s3_key:
        try:
            loop = asyncio.get_event_loop()
            s3 = boto3.client("s3")
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                tmp_path = tmp.name
            await loop.run_in_executor(
                None,
                lambda: s3.download_file(os.getenv("S3_BUCKET"), session.pdf_s3_key, tmp_path)
            )
            import pdfplumber
            with pdfplumber.open(tmp_path) as pdf:
                resume_text = "\n".join(p.extract_text() or "" for p in pdf.pages)
            os.unlink(tmp_path)
        except Exception:
            resume_text = None

    # ── 케이스 3: 이력서 없음 → resume_text=None, 직무 기반 질문만 생성 ──

    questions_data = await generate_questions(
        target_job=session.target_job,
        question_types=session.question_types,
        question_count=session.question_count,
        resume_text=resume_text,
    )

    if not questions_data:
        raise HTTPException(status_code=500, detail="질문 생성 실패")

    saved = []
    for q in questions_data:
        question = Question(
            session_id=session_id,
            question_text=q["question_text"],
            question_type=q.get("question_type", "general"),
            order_num=q.get("order_num"),
        )
        db.add(question)
        saved.append(question)

    await db.flush()
    await db.commit()
    for q in saved:
        await db.refresh(q)

    return [
        {
            "question_id": q.question_id,
            "question_text": q.question_text,
            "question_type": q.question_type,
            "order_num": q.order_num,
        }
        for q in saved
    ]

#세션별 질문 조회 
@router.post("/sessions/{session_id}/questions")
async def save_questions(
    session_id: int,
    questions: List[dict],
    db: AsyncSession = Depends(get_db)
):
    s_result = await db.execute(
        select(QuestionSession).where(QuestionSession.session_id == session_id)
    )
    if not s_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Session not found")

    saved = []
    for q in questions:
        question = Question(
            session_id=session_id,
            question_text=q["question_text"],
            question_type=q.get("question_type", "general"),
            order_num=q.get("order_num"),
        )
        db.add(question)
        saved.append(question)

    await db.flush()
    await db.commit()
    for q in saved:
        await db.refresh(q)

    return [
        {
            "question_id": q.question_id,
            "question_text": q.question_text,
            "question_type": q.question_type,
            "order_num": q.order_num,
        }
        for q in saved
    ]

#세션별 질문 조회 
@router.get("/sessions/{session_id}/questions")
async def get_questions(session_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Question)
        .where(Question.session_id == session_id)
        .order_by(Question.order_num)
    )
    return result.scalars().all()

#질문 단건 조회 
@router.get("/questions/{question_id}")
async def get_question(question_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Question).where(Question.question_id == question_id)
    )
    question = result.scalar_one_or_none()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    return question

##질문 저장하기 토글 
@router.patch("/questions/{question_id}")
async def toggle_save_question(question_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Question).where(Question.question_id == question_id)
    )
    question = result.scalar_one_or_none()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    question.is_saved = not question.is_saved
    await db.commit()
    await db.refresh(question)
    return {"question_id": question_id, "is_saved": question.is_saved}

##유저별 저장된 질문 리스트 조회 
@router.get("/users/{user_id}/saved-questions")
async def get_saved_questions(user_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Question)
        .join(QuestionSession, Question.session_id == QuestionSession.session_id)
        .where(
            QuestionSession.user_id == user_id,
            Question.is_saved == True
        )
        .order_by(Question.question_id.desc())
    )
    questions = result.scalars().all()
    return [
        {
            "question_id": q.question_id,
            "question_text": q.question_text,
            "question_type": q.question_type,
            "session_id": q.session_id,
        }
        for q in questions
    ]

#질문별 답변 제출 
@router.post("/questions/{question_id}/answers")
async def submit_answer(
    question_id: int,
    session_id: int = Query(...),
    audio_file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    q_result = await db.execute(
        select(Question).where(Question.question_id == question_id)
    )
    question = q_result.scalar_one_or_none()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    suffix = os.path.splitext(audio_file.filename)[1] or ".m4a"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await audio_file.read())
        tmp_path = tmp.name

    try:
        s3_key = f"audio/session_{session_id}/q_{question_id}/{audio_file.filename}"
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: boto3.client("s3").upload_file(
                tmp_path, os.getenv("S3_BUCKET"), s3_key
            )
        )

        stt_text, audio_scores = await asyncio.gather(
            transcribe_audio(tmp_path),
            analyze_audio(tmp_path),
        )

        filler_count = count_filler_words(stt_text)

        answer = QuestionAnswer(
            question_id=question_id,
            session_id=session_id,
            answer_text=stt_text,
            audio_s3_key=s3_key,
        )
        db.add(answer)
        await db.flush()

        fb_data = await generate_question_feedback(
            question_text=question.question_text,
            stt_text=stt_text,
            audio_scores=audio_scores,
        )

        feedback = QuestionFeedback(
            answer_id=answer.answer_id,
            question_id=question_id,
            strength=fb_data["strength"],
            weakness=fb_data["weakness"],
            suggestion=fb_data["suggestion"],
            score=fb_data["score"],
        )
        db.add(feedback)
        await db.commit()
        await db.refresh(answer)

        return {
            "answer_id": answer.answer_id,
            "stt_text": stt_text,
            "filler_word_count": filler_count,
            "audio_scores": audio_scores,
            "feedback": fb_data,
        }

    finally:
        os.unlink(tmp_path)

#질문별 답변 조회
@router.get("/questions/{question_id}/answers/{answer_id}")
async def get_answer(
    question_id: int,
    answer_id: int,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(
        select(QuestionAnswer)
        .where(
            QuestionAnswer.answer_id == answer_id,
            QuestionAnswer.question_id == question_id,
        )
    )
    answer = result.scalar_one_or_none()
    if not answer:
        raise HTTPException(status_code=404, detail="Answer not found")

    fb_result = await db.execute(
        select(QuestionFeedback).where(QuestionFeedback.answer_id == answer_id)
    )
    feedback = fb_result.scalar_one_or_none()

    return {
        "answer_id": answer.answer_id,
        "stt_text": answer.answer_text,
        "audio_s3_key": answer.audio_s3_key,
        "created_at": answer.created_at,
        "feedback": {
            "strength": feedback.strength if feedback else None,
            "weakness": feedback.weakness if feedback else None,
            "suggestion": feedback.suggestion if feedback else None,
            "score": feedback.score if feedback else None,
        }
    }

#세션별 질문 + 답변 + 피드백 + 저장된 질문 정보 조회
@router.get("/sessions/{session_id}/result")
async def get_session_result(session_id: int, db: AsyncSession = Depends(get_db)):
    q_result = await db.execute(
        select(Question)
        .where(Question.session_id == session_id)
        .order_by(Question.order_num)
    )
    questions = q_result.scalars().all()

    result = []
    for q in questions:
        a_result = await db.execute(
            select(QuestionAnswer)
            .where(QuestionAnswer.question_id == q.question_id)
            .order_by(QuestionAnswer.created_at.desc())
        )
        answer = a_result.scalars().first()

        feedback = None
        if answer:
            fb_result = await db.execute(
                select(QuestionFeedback)
                .where(QuestionFeedback.answer_id == answer.answer_id)
            )
            feedback = fb_result.scalar_one_or_none()

        result.append({
            "question_id": q.question_id,
            "question_text": q.question_text,
            "question_type": q.question_type,
            "order_num": q.order_num,
            "is_saved": q.is_saved,
            "answer": {
                "answer_id": answer.answer_id if answer else None,
                "stt_text": answer.answer_text if answer else None,
            },
            "feedback": {
                "strength": feedback.strength if feedback else None,
                "weakness": feedback.weakness if feedback else None,
                "suggestion": feedback.suggestion if feedback else None,
                "score": feedback.score if feedback else None,
            }
        })

    return result

#세션별 질문 + 답변 + 피드백 요약 
@router.get("/sessions/{session_id}/summary")
async def get_session_summary(session_id: int, db: AsyncSession = Depends(get_db)):
    s_result = await db.execute(
        select(QuestionSession).where(QuestionSession.session_id == session_id)
    )
    session = s_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    q_result = await db.execute(
        select(Question).where(Question.session_id == session_id)
    )
    questions = q_result.scalars().all()

    feedbacks = []
    for q in questions:
        a_result = await db.execute(
            select(QuestionAnswer)
            .where(QuestionAnswer.question_id == q.question_id)
            .order_by(QuestionAnswer.created_at.desc())
        )
        answer = a_result.scalars().first()
        if answer:
            fb_result = await db.execute(
                select(QuestionFeedback)
                .where(QuestionFeedback.answer_id == answer.answer_id)
            )
            feedback = fb_result.scalar_one_or_none()
            if feedback:
                feedbacks.append({
                    "question": q.question_text,
                    "stt_text": feedback.strength,
                    "score": feedback.score,
                })

    summary = await generate_session_feedback(
        feedbacks=feedbacks,
        target_job=session.target_job
    )
    return summary

#유저의 이력서 분석 결과 가져오기 
@router.get("/users/{user_id}/analyses")
async def get_user_analyses(
    user_id: str,
    db: AsyncSession = Depends(get_db)
):
    resume_result = await db.execute(
        select(Resume).where(Resume.user_id == user_id)  
    )
    resume_ids = [r.resume_id for r in resume_result.scalars().all()]

    if not resume_ids:
        return []

    ana_result = await db.execute(
        select(ResumeAnalysis)
        .where(ResumeAnalysis.resume_id.in_(resume_ids))
        .order_by(ResumeAnalysis.created_at.desc())
    )
    analyses = ana_result.scalars().all()

    return [
        {
            "analysis_id": a.analysis_id,
            "resume_id": a.resume_id,
            "total_score": a.total_score,
            "resume_score": a.resume_score,
            "cover_letter_score": a.cover_letter_score,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in analyses
    ]