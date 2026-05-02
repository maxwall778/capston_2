##예상질문 GPT 피드백 생성

import json
from openai import AsyncOpenAI
from typing import List, Optional

client = AsyncOpenAI()


TYPE_PROMPTS = {
    "technical": "직무 관련 기술 지식을 검증하는 질문 (언어, 프레임워크, 알고리즘, 설계 등)",
    "behavioral": "지원자의 인성, 가치관, 협업 태도, 갈등 해결 방식을 파악하는 질문",
    "project": "지원자가 업로드한 이력서 내용을 기반으로 실제 프로젝트 경험을 묻는 질문",
    "competency": "논리적 사고력, 문제 해결 능력, 커뮤니케이션, 자기 주도성을 평가하는 질문",
    "industry": "해당 직무 관련 최신 산업 동향, 시사 이슈, 기술 트렌드에 대한 견해를 묻는 질문",
}
TYPE_PROMPTS = {
    "technical": "직무 관련 기술 지식을 검증하는 질문 (언어, 프레임워크, 알고리즘, 설계 등)",
    "behavioral": "지원자의 인성, 가치관, 협업 태도, 갈등 해결 방식을 파악하는 질문",
    "project": "지원자가 업로드한 이력서 내용을 기반으로 실제 프로젝트 경험을 묻는 질문",
    "competency": "논리적 사고력, 문제 해결 능력, 커뮤니케이션, 자기 주도성을 평가하는 질문",
    "industry": "해당 직무 관련 최신 산업 동향, 시사 이슈, 기술 트렌드에 대한 견해를 묻는 질문",
}
async def generate_questions(
    target_job: str,
    question_types: List[str],
    question_count: int,
    resume_text: Optional[str] = None,
) -> List[dict]:

    types_description = "\n".join([
        f"- {t}: {TYPE_PROMPTS.get(t, t)}"
        for t in question_types
    ])

    # 이력서 있으면 모든 유형에 반영
    resume_section = ""
    if resume_text:
        resume_section = f"""
[지원자 이력서/자기소개서 - 모든 질문 생성 시 반드시 참고]
{resume_text[:2000]}
"""

    per_type = max(1, question_count // len(question_types))
    remainder = question_count - (per_type * len(question_types))

    # 이력서 유무에 따라 주의사항 분기
    resume_notice = (
        "- 이력서에 언급된 프로젝트명, 기술 스택, 경험을 구체적으로 언급하여 질문 생성 (예: '이력서에서 FastAPI를 사용했는데...')"
        if resume_text else
        "- 이력서가 없으므로 희망 직무 기반 일반적인 질문 생성"
    )

    prompt = f"""
당신은 전문 면접관입니다. 아래 조건에 맞는 면접 질문을 생성하고 JSON으로만 응답하세요.

[조건]
- 희망 직무: {target_job}
- 총 질문 개수: {question_count}개
- 질문 유형 및 설명:
{types_description}
- 유형별 균등 배분 (유형당 약 {per_type}개, 나머지 {remainder}개는 첫 번째 유형에 추가)

{resume_section}

[주의사항]
{resume_notice}
- industry 유형은 {target_job} 직무와 관련된 최신 트렌드/이슈 반영
- 질문은 실제 면접에서 사용할 수 있을 만큼 구체적으로 작성
- project 유형은 반드시 이력서 내용 기반으로 실제 프로젝트명/기술을 언급

다음 JSON 형식으로만 응답하세요:
{{
  "questions": [
    {{
      "question_text": "질문 내용",
      "question_type": "technical, behavioral, project, competency, industry 중 하나",
      "order_num": 1
    }}
  ]
}}
"""
    try:
        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.7,
        )
        result = json.loads(response.choices[0].message.content)
        return result.get("questions", [])
    except Exception:
        return []
    
    
#질문 피드백 
async def generate_question_feedback(
    question_text: str,
    stt_text: str,
    audio_scores: dict
) -> dict:
    """질문별 피드백 생성 → QuestionFeedback 테이블용"""
    prompt = f"""
당신은 전문 면접 코치입니다. 아래 면접 답변을 분석하고 JSON으로만 응답하세요.

[면접 질문]
{question_text}

[지원자 답변 (STT)]
{stt_text}

[음성 분석 데이터]
- 발화속도: {audio_scores['tempo']} BPM → {audio_scores['speed_feedback']}
- 멈춤 횟수: {audio_scores['pause_count']}회 → {audio_scores['stutter_feedback']}
- 실제 발화 비율: {audio_scores['speech_ratio'] * 100:.0f}% (낮을수록 침묵이 많음)
- 억양 변화 점수: {audio_scores['intonation_score']}/100 → {audio_scores['intonation_feedback']}
- 자신감 점수: {audio_scores['confidence_score']}/100
- 답변 길이: {audio_scores['duration_sec']}초

다음 JSON 형식으로만 응답하세요:
{{
  "strength": "답변 내용 + 목소리(발화속도, 억양, 자신감) 잘한 점 2~3문장",
  "weakness": "답변 내용 + 목소리(발화속도, 억양, 더듬음, 자신감) 부족한 점 2~3문장",
  "suggestion": "내용과 목소리를 함께 고려한 구체적 개선 방법 2~3문장",
  "score": 0~100 사이 정수
}}
"""
    try:
        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.4,
        )
        result = json.loads(response.choices[0].message.content)
        return {
            "strength": result.get("strength", ""),
            "weakness": result.get("weakness", ""),
            "suggestion": result.get("suggestion", ""),
            "score": int(result.get("score", 50)),
        }
    except Exception:
        return {"strength": "",
                 "weakness": "", 
                 "suggestion": "피드백 생성 실패", 
                 "score": 50}

#세션 종합 피드백 
async def generate_session_feedback(feedbacks: List[dict], target_job: str = None) -> dict:
    """세션 종합 피드백 생성"""
    summary_text = "\n".join([
        f"Q{i+1}. {a['question']}\n답변 요약: {a['stt_text']}\n점수: {a['score']}"
        for i, a in enumerate(feedbacks)
    ])
    prompt = f"""
당신은 전문 면접 코치입니다. 전체 면접 세션을 종합 평가하고 JSON으로만 응답하세요.

지원 직무: {target_job or "미지정"}

[전체 문답 요약]
{summary_text}

다음 JSON 형식으로만 응답하세요:
{{
  "total_score": 0~100 사이 실수,
  "summary": "전체 총평 (3-4문장)",
  "strength_summary": "공통 강점 요약",
  "weakness_summary": "공통 약점 요약",
  "recommendation": "우선 개선 사항 및 다음 준비 방향"
}}
"""
    try:
        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.3,
        )
        result = json.loads(response.choices[0].message.content)
        return {
            "total_score": float(result.get("total_score", 50)),
            "summary": result.get("summary", ""),
            "strength_summary": result.get("strength_summary", ""),
            "weakness_summary": result.get("weakness_summary", ""),
            "recommendation": result.get("recommendation", ""),
        }
    except Exception:
        return {
            "total_score": 50.0,
            "summary": "종합 피드백 생성 실패",
            "strength_summary": "",
            "weakness_summary": "",
            "recommendation": ""
        }