# 이력서/자소서가 비었는지 감지
import re


RESUME_LABEL_KEYWORDS = [
    "기초사항", "학력사항", "경험 및 역량", "자격증 및 어학 능력",
    "경력사항", "봉사활동", "성 명", "생년월일", "전화번호", "이메일",
    "재학기간", "학교명", "학과", "졸업여부", 
    "구분(예: 대외활동, 프로젝트 등)", "활동 내용", "활동 기간",
    "근무기간", "근무처","직위", "담당업무", 
    "기관명", "기간", "봉사활동내용",
    "이 력 서",
]

COVER_LETTER_MARKERS = [
    "자기소개서",
    "지원 동기",
    "지원동기"
    "직무 관련 경험 및 문제 해결 경험",
    "직무관련경험",
    "문제해결경험",
    "직무관련경험및문제해결경험",
    "협업 경험",
    "협업경험",
    "입사 후 포부",
    "입사후포부"
    "자기 소개서",
    "자 기 소 개 서",
    "직무관련경험 및 문제해결경험",
    "입사후 포부",
    "지원사항"

]


def split_resume_coverletter(full_text: str) -> tuple[str, str]:
    for marker in COVER_LETTER_MARKERS:
        match = re.search(re.escape(marker), full_text)
        if match:
            idx = match.start()
            print(f"매칭된 마커: '{marker}', idx: {idx}")
            print(f"리턴값 - resume 길이: {len(full_text[:idx])}, cover 길이: {len(full_text[idx:])}")
            return full_text[:idx], full_text[idx:]
    print("마커 못 찾음 → cover 빈값 리턴")
    return full_text, ""

# section_detect.py의 decide_has_sections 안에 추가
def decide_has_sections(resume_text: str, cover_text: str) -> tuple[bool, bool]:
    resume_clean = resume_text
    for label in RESUME_LABEL_KEYWORDS:
        resume_clean = resume_clean.replace(label, "")
    
    resume_content = re.sub(r"[\s\W_]+", "", resume_clean)
    cover_content = re.sub(r"[\s\W_]+", "", cover_text)

    print(f"resume_clean 내용: {repr(resume_clean[:200])}")  # ← 여기에 추가
    print(f"resume 순수 내용 길이: {len(resume_content)}")
    print(f"cover 순수 내용 길이: {len(cover_content)}")

    has_resume = len(resume_content) >= 50
    has_cover = len(cover_content) >= 50
    return has_resume, has_cover

