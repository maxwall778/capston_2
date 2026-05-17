import json
import re
from typing import Any

from fastapi import HTTPException, status
from openai import AsyncOpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import settings
from backend.db.models import AnalysisSkill, Resume, ResumeAnalysis, User



client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)


def _normalize_text(value: str | None) -> str:
    return (value or "").strip()


def _parse_grade_number(grade: str) -> int | None:
    match = re.search(r"\d+", grade or "")
    if match is None:
        return None
    return int(match.group())


def _build_resume_analysis_context(result_json: Any) -> str:
    if not result_json:
        return ""

    try:
        context = json.dumps(result_json, ensure_ascii=False)
    except TypeError:
        context = str(result_json)

    context = re.sub(r"\s+", " ", context).strip()
    if len(context) > 2500:
        return f"{context[:2500]}... (truncated)"
    return context


def classify_user_state(grade: str, target_job: str) -> str:
    if not _normalize_text(target_job):
        return "no_target"

    grade_number = _parse_grade_number(grade)
    if grade_number in (1, 2):
        return "lower_grade"
    if grade_number in (3, 4):
        return "upper_grade"

    normalized_grade = _normalize_text(grade).lower()
    graduate_keywords = (
        "졸업",
        "졸업예정",
        "졸업 예정",
        "graduate",
        "graduated",
        "expected_graduation",
    )
    if any(keyword in normalized_grade for keyword in graduate_keywords):
        return "graduate"

    return "graduate"


def build_strategy(
    state: str,
    recommendation_type: str,
    missing_skills: list[str],
    target_job: str,
) -> str:
    target_text = _normalize_text(target_job) or "아직 정해지지 않은 희망직무"
    strategy_by_state = {
        "no_target": [
            "희망직무가 없으면 반드시 1단계에 적성검사 또는 직업흥미검사를 포함한 직무 탐색 단계를 생성한다.",
            "희망직무가 없더라도 전공 기반 직무 추천과 커리어 방향 제안을 함께 포함한다.",
            "전공과 연결되는 직무군을 3개 이상 비교하고, 각 직무에서 요구하는 대표 기술과 실제 업무를 제시한다.",
            "동아리, 공모전, 대외활동, 짧은 프로젝트, 현직자 인터뷰처럼 직무 적합도를 검증할 수 있는 활동을 포함한다.",
        ],
        "lower_grade": [
            f"{target_text} 진입을 위한 3~5단계 로드맵으로 구성한다.",
            "전공 기초 수업, 직무 관련 기초 기술, 자격증, 영어 공부, 공모전/대외활동을 반드시 포함한다.",
            "기초 단계라도 추천은 희망직무와 직접 연결하고, 과목명/기술명/도구명/활동명을 구체적으로 작성한다.",
        ],
        "upper_grade": [
            f"{target_text} 취업 준비와 직접 연결되는 3~5단계 로드맵으로 구성한다.",
            "프로젝트, 인턴, 포트폴리오, 실무 기술을 반드시 포함한다.",
            "프로젝트는 구체적인 주제, 사용 기술, 산출물, 희망직무 적합성을 증명하는 방법까지 제시한다.",
        ],
        "graduate": [
            f"{target_text} 지원을 위한 3~5단계 취업 전략 로드맵으로 구성한다.",
            "졸업/졸업예정 사용자는 학생 활동이 아니라 실제 커리어 진입 중심으로 추천한다.",
            "취업 전략, 지원 직무별 채용 공고 분석, 실무 프로젝트, 포트폴리오 정리, 면접 준비를 반드시 포함한다.",
            "인턴 또는 주니어 포지션 지원과 졸업 후 커리어 경로 제안을 반드시 포함한다.",
            "채용 공고의 요구 기술과 현재 경험을 연결해 즉시 실행 가능한 지원 행동을 제시한다.",
            "동아리, 학생회, 단순 공모전, 학부 수업 수강 중심 추천은 하지 않는다.",
            "직무와 직접 연결되는 실무형 부트캠프, 인턴, 포트폴리오 프로젝트는 포함할 수 있다.",
        ],
    }

    strategy_lines = strategy_by_state.get(state, strategy_by_state["graduate"])

    if recommendation_type == "analysis_based":
        missing_text = ", ".join(skill for skill in missing_skills if _normalize_text(skill))
        if missing_text:
            strategy_lines = [
                *strategy_lines,
                f"이 추천은 analysis_based이므로 missing_skills({missing_text})를 로드맵 전반에 반드시 반영한다.",
                "부족한 기술마다 학습 주제, 미니 프로젝트, 포트폴리오 반영 방법, 측정 가능한 산출물 같은 보완 활동을 포함한다.",
            ]
        else:
            strategy_lines = [
                *strategy_lines,
                "이 추천은 analysis_based이지만 missing_skills가 비어 있으므로 사용자 프로필과 분석 결과를 바탕으로 실무 역량 강화 활동을 제시한다.",
            ]
    else:
        strategy_lines = [
            *strategy_lines,
            "이 추천은 profile_based이므로 전공, 학년, 희망직무, 경험수준만 사용하고 이력서 내용은 과도하게 추정하지 않는다.",
        ]

    return "\n".join(f"- {line}" for line in strategy_lines)


async def generate_career_roadmap(
    major: str,
    grade: str,
    target_job: str,
    experience_level: str,
    missing_skills: list[str],
    strategy: str,
    resume_analysis_context: str,
) -> dict[str, Any]:
    missing_skills_text = "\n".join(f"- {skill}" for skill in missing_skills) if missing_skills else "- 없음"

    prompt = f"""
너는 대학생과 취업 준비생을 위한 커리어 코치다.

사용자 프로필:
- 전공: {major}
- 학년: {grade}
- 희망직무: {target_job or "없음"}
- 경험수준: {experience_level}

이력서 분석에서 확인된 부족한 기술:
{missing_skills_text}

이력서 분석 요약:
{resume_analysis_context or "없음"}

추천 전략:
{strategy}

위 추천 전략을 반드시 반영해서 개인화된 커리어 로드맵을 생성하라.

출력 규칙:
- 모든 JSON 값은 한국어로 작성한다.
- 반드시 3단계 이상 5단계 이하로 구성하며, 이 조건을 절대 위반하지 않는다.
- 모든 추천은 희망직무와 직접 연결한다. 희망직무가 없으면 전공 기반 직무 탐색과 적성 검증에 연결한다.
- "열심히 공부", "프로젝트 경험 쌓기", "역량 강화"처럼 추상적인 표현을 쓰지 않는다.
- 모든 추천은 희망직무의 실제 업무와 채용 공고에서 요구되는 역량을 기준으로 작성한다.
- 특정 직무 예시에 의존하지 말고, 희망직무에 맞는 기술, 도구, 활동을 스스로 판단하여 작성한다.
- 각 추천 항목은 반드시 사용 기술, 수행 활동, 결과물 중 하나 이상을 포함한다.
- 각 추천 항목에는 해당 내용이 희망직무와 어떻게 연결되는지 드러나야 한다.
- 희망직무가 없으면 직무 탐색 중심으로 작성하고, 적성검사, 직무 비교, 다양한 경험을 포함한다.
- 각 단계마다 실행 가능한 추천을 3개 이상 제시한다.
- analysis_based 로드맵에서는 missing_skills를 관련 추천에 반드시 포함하고, 구체적인 보완 활동을 함께 제시한다.
- 사용자가 졸업 또는 졸업 예정이면 학생 활동이 아니라 취업 실행 중심으로 작성한다.
- 졸업/졸업예정자에게는 동아리, 학생회, 단순 공모전, 학부 수업 위주의 추천을 하지 않는다.
- 졸업/졸업예정자에게는 인턴, 주니어 포지션, 포트폴리오, 면접 준비, 실무 프로젝트, 커리어 경로를 중심으로 추천한다.

반드시 아래 JSON 객체만 반환한다:
{{
  "roadmap_title": "...",
  "stages": [
    {{
      "stage_level": 1,
      "stage_name": "...",
      "recommendations": ["...", "..."]
    }}
  ]
}}
""".strip()

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.7,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OpenAI API 호출에 실패했습니다: {exc}",
        ) from exc

    content = response.choices[0].message.content
    if not content:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenAI 응답이 비어 있습니다.",
        )

    try:
        return json.loads(content)
    except json.JSONDecodeError:
        cleaned = re.sub(r"^```json\s*|\s*```$", "", content.strip(), flags=re.MULTILINE)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="OpenAI 응답을 JSON으로 파싱할 수 없습니다.",
            ) from exc


async def get_career_recommendation(db: AsyncSession, user_id: str) -> dict[str, Any]:
    user_result = await db.execute(select(User).where(User.user_id == user_id))
    user = user_result.scalar_one_or_none()


    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="사용자를 찾을 수 없습니다.",
        )

    major = user.major or ""
    grade = user.grade or ""
    target_job = user.target_job or ""
    experience_level = user.experience_level or ""

    resume_result = await db.execute(
        select(Resume)
        .where(Resume.user_id == user_id)
        .order_by(Resume.created_at.desc(), Resume.resume_id.desc())
        .limit(1)
    )
    resume = resume_result.scalars().first()

    analysis = None
    recommendation_type = "profile_based"
    missing_skills: list[str] = []
    resume_analysis_context = ""

    if resume is not None:
        analysis_result = await db.execute(
            select(ResumeAnalysis)
            .where(ResumeAnalysis.resume_id == resume.resume_id)
            .order_by(ResumeAnalysis.created_at.desc(), ResumeAnalysis.analysis_id.desc())
            .limit(1)
        )
        analysis = analysis_result.scalars().first()

    if analysis is not None:
        recommendation_type = "analysis_based"
        resume_analysis_context = _build_resume_analysis_context(analysis.result_json)

        skill_result = await db.execute(
            select(AnalysisSkill.raw_skill_name)
            .where(
                AnalysisSkill.analysis_id == analysis.analysis_id,
                AnalysisSkill.skill_category == "missing",
            )
            .order_by(AnalysisSkill.raw_skill_name.asc())
        )
        missing_skills = list(skill_result.scalars().all())

    user_state = classify_user_state(grade=grade, target_job=target_job)
    strategy = build_strategy(
        state=user_state,
        recommendation_type=recommendation_type,
        missing_skills=missing_skills,
        target_job=target_job,
    )
   
    roadmap = await generate_career_roadmap(
        major=major,
        grade=grade,
        target_job=target_job,
        experience_level=experience_level,
        missing_skills=missing_skills,
        strategy=strategy,
        resume_analysis_context=resume_analysis_context,
    )
    return { 
        "type": recommendation_type, 
        "user_id": user_id, 
        "roadmap_title": roadmap.get("roadmap_title", ""), 
        "stages": roadmap.get("stages", []), 
        "message": "success", 
        }
  