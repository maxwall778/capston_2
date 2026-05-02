from fastapi import APIRouter, Depends, File, UploadFile, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import uuid, json, re, hashlib
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List
import inspect
from starlette.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse
from backend.db.session import get_db
from backend.db import crud
from backend.aws.s3 import upload_fileobj, get_object_bytes, put_json
from backend.services.pdf_extract import extract_text_from_pdf_bytes
from backend.core.deps import get_current_user
from backend.services.s3_service import load_json_from_s3
from backend.services.openai_analyze import analyze_with_profile
from backend.services.kmooc_client import search_kmooc_courses
from backend.services.hrdnet_client import search_training_courses
from backend.services.section_detect import split_resume_coverletter, decide_has_sections, COVER_LETTER_MARKERS
from backend.services.s3_service import generate_template_presigned_url
from backend.db.models import Resume, ResumeAnalysis
from backend.services.work24_client import (
    fetch_duty_info,
    normalize_duty_result,
    get_ncs_codes_by_job_text,
)
from backend.services.ncs_client import get_qualifications_by_ncs_code


router = APIRouter(prefix="/resumes", tags=["resumes"])


def _content_len(s: str) -> int:
    return len(re.sub(r"[\s\W_]+", "", s))


def _job_cache_key(target_job: str) -> str:
    norm = (target_job or "").strip()
    digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:32]
    return f"work24-cache/target-job/{digest}/latest.json"


def _is_cache_fresh(cached_at_iso: Optional[str], ttl_days: int) -> bool:
    if not cached_at_iso:
        return False
    try:
        cached_at = datetime.fromisoformat(cached_at_iso.replace("Z", "+00:00"))
    except Exception:
        return False
    return datetime.now(timezone.utc) - cached_at < timedelta(days=ttl_days)


async def _fetch_work24_raw(target_job: str, limit: int = 3):
    if inspect.iscoroutinefunction(fetch_duty_info):
        return await fetch_duty_info(job_cont=target_job, limit=limit)
    return await run_in_threadpool(fetch_duty_info, job_cont=target_job, limit=limit)


async def get_work24_context_shared_cached(target_job: str, ttl_days: int = 7) -> Optional[Dict[str, Any]]:
    if not target_job or target_job == "미입력":
        return None

    cache_key = _job_cache_key(target_job)

    try:
        cached = load_json_from_s3(cache_key)
        if isinstance(cached, dict) and _is_cache_fresh(cached.get("cached_at"), ttl_days):
            return cached.get("work24_context")
    except Exception:
        pass

    try:
        raw = await _fetch_work24_raw(target_job, limit=3)
        duties = normalize_duty_result(raw) or []
    except Exception:
        return None

    top = duties[0] if duties else None
    work24_context = {
        "target_job": target_job,
        "duty_name": (top or {}).get("name"),
        "definition": (top or {}).get("definition"),
        "big_category": (top or {}).get("big_category"),
        "middle_category": (top or {}).get("middle_category"),
        "small_category": (top or {}).get("small_category"),
        "skills_and_knowledge": ((top or {}).get("skills_and_knowledge") or [])[:20],
    }

    payload = {
        "cached_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "ttl_days": ttl_days,
        "work24_context": work24_context,
    }

    try:
        put_json(cache_key, json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    except Exception:
        pass

    return work24_context


def filter_relevant_qualifications(all_quals: list, top_n: int = 5) -> list:
    seen = set()
    unique = []
    for q in all_quals:
        name = q.get("qualification_name", "")
        if name and name not in seen:
            seen.add(name)
            unique.append(q)
    return unique[:top_n]


async def build_ncs_context_from_profile(user_profile: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    target_job = user_profile.get("target_job", "")
    if not target_job or target_job == "미입력":
        return None

    ncs_codes = get_ncs_codes_by_job_text(target_job)
    if not ncs_codes:
        return None

    all_quals: List[dict] = []
    for code in ncs_codes[:3]:
        try:
            items = get_qualifications_by_ncs_code(code)
            all_quals.extend(items)
        except Exception:
            continue

    recommended = filter_relevant_qualifications(all_quals, top_n=5)
    if not recommended:
        return None

    return {
        "target_job": target_job,
        "ncs_codes": ncs_codes,
        "recommended_qualifications": recommended,
    }


def validate_total_score(result: dict) -> dict:
    sb = result.get("score_breakdown") or {}
    if not sb:
        return result
    calculated = round(
        sb.get("job_fit", 0) * 0.30 +
        sb.get("completeness", 0) * 0.25 +
        sb.get("specificity", 0) * 0.20 +
        sb.get("cover_persuasiveness", 0) * 0.15 +
        sb.get("growth_potential", 0) * 0.10
    )
    result["total_score"] = calculated
    return result


# ── 업로드 ──────────────────────────────────────────
@router.post("/upload")
async def upload(                                          # ← def → async def
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),                   # ← Session → AsyncSession
    current_user=Depends(get_current_user),
):
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="PDF만 업로드 가능합니다.")

    pdf_bytes = await file.read()                         # ← await 추가
    full_text = extract_text_from_pdf_bytes(pdf_bytes)

    resume_text, cover_text = split_resume_coverletter(full_text)
    has_resume, has_cover = decide_has_sections(resume_text, cover_text)

    print("has_resume:", has_resume, "/ has_cover:", has_cover)

    if not has_resume:
        raise HTTPException(status_code=400, detail="이력서 내용을 찾을 수 없습니다.")
    if not has_cover:
        raise HTTPException(status_code=400, detail="자기소개서를 입력해주세요.")

    import io
    s3_key = f"resumes/{current_user.user_id}/{uuid.uuid4()}/{file.filename}"
    await run_in_threadpool(upload_fileobj, io.BytesIO(pdf_bytes), s3_key, "application/pdf")

    resume = await crud.create_resume(                    # ← await 추가
        db,
        user_id=current_user.user_id,
        original_filename=file.filename,
        pdf_s3_key=s3_key,
        target_job=current_user.target_job,
    )
    return {"resume_id": resume.resume_id, "pdf_s3_key": resume.pdf_s3_key}


# ── 분석 ──────────────────────────────────────────
@router.post("/{resume_id}/analyze")
async def analyze_resume(
    resume_id: int,
    db: AsyncSession = Depends(get_db),                   # ← Session → AsyncSession
    current_user=Depends(get_current_user),
):
    resume = await crud.get_resume(db, resume_id)         # ← await 추가
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    if resume.user_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="Not allowed")

    user_profile = await crud.get_user_profile(db, user_id=current_user.user_id) or {}  # ← await
    target_job = user_profile.get("target_job", "미입력")

    pdf_bytes = await run_in_threadpool(get_object_bytes, resume.pdf_s3_key)
    full_text = extract_text_from_pdf_bytes(pdf_bytes)
    resume_text, cover_text = split_resume_coverletter(full_text)
    has_resume, has_cover = decide_has_sections(resume_text, cover_text)

    work24_context = await get_work24_context_shared_cached(target_job=target_job, ttl_days=7)
    ncs_context = await build_ncs_context_from_profile(user_profile=user_profile)
    kmooc_context = []
    hrdnet_context = []

    if target_job and target_job != "미입력":
        kmooc_context = search_kmooc_courses(keyword=target_job, num_of_rows=5)
        ncs_cd = ""
        if ncs_context:
            codes = ncs_context.get("ncs_codes", [])
            ncs_cd = codes[0] if codes else ""
        hrdnet_context = search_training_courses(keyword=target_job, ncs_cd=ncs_cd, page_size=5)

    def _call_analyze():
        return analyze_with_profile(
            resume_text=resume_text,
            cover_text=cover_text,
            has_resume=has_resume,
            has_cover=has_cover,
            username=user_profile.get("username", "미입력"),
            major=user_profile.get("major", "미입력"),
            grade=user_profile.get("grade", "미입력"),
            target_job=target_job,
            experience_level=user_profile.get("experience_level", "미입력"),
            work24_context=work24_context,
            ncs_context=ncs_context,
            kmooc_context=kmooc_context,
            hrdnet_context=hrdnet_context,
        )

    result = await run_in_threadpool(_call_analyze)
    result = validate_total_score(result)
    result_key = f"resume-analyses/{current_user.user_id}/{resume_id}/latest.json"
    await run_in_threadpool(put_json, result_key, json.dumps(result, ensure_ascii=False).encode("utf-8"))

    competency = result.get("competency_scores") or {}
    scores = {
        "total_score":          result.get("total_score"),
        "resume_score":         (result.get("resume") or {}).get("score"),
        "cover_letter_score":   (result.get("cover_letter") or {}).get("score"),
        "technical_score":      (competency.get("technical") or {}).get("score"),
        "passion_score":        (competency.get("passion") or {}).get("score"),
        "communication_score":  (competency.get("communication") or {}).get("score"),
        "collaboration_score":  (competency.get("collaboration") or {}).get("score"),
        "problem_solving_score":(competency.get("problem_solving") or {}).get("score"),
    }
    await crud.upsert_resume_analysis(                    # ← await 추가
        db,
        resume_id=resume_id,
        result_json=result,
        result_s3_key=result_key,
        **scores,
    )

    return {"resume_id": resume_id, "result_s3_key": result_key, "result": result}


# ── 분석 결과 조회 (public) ────────────────────────
@router.get("/{resume_id}/analysis/public")
async def get_resume_analysis_public(                     # ← async def
    resume_id: int,
    db: AsyncSession = Depends(get_db),                   # ← AsyncSession
):
    resume = await crud.get_resume(db, resume_id)         # ← await
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")

    analysis = await crud.get_resume_analysis(db, resume_id=resume_id)  # ← await
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis not found")

    try:
        result = load_json_from_s3(analysis.result_s3_key)
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to load analysis result from storage.")

    return {
        "resume_id": resume_id,
        "created_at": analysis.created_at,
        "result": result,
    }


# ── 템플릿 다운로드 ──────────────────────────────
@router.get("/template/download")
def download_resume_template():
    presigned_url = generate_template_presigned_url()
    return RedirectResponse(url=presigned_url, status_code=302)