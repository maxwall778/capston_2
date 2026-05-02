# backend/services/work24_client.py

import httpx
import re
from typing import Optional, List, Tuple, Dict, Any

# ── 엔드포인트 ──────────────────────────────────────
# 직업정보 - 직업사전 (드롭다운용: 키워드 → 직업명/코드 목록)
JOB_DICT_URL = "https://www.work24.go.kr/cm/openApi/call/wk/callOpenApiSvcInfo212L50.do"
JOB_DICT_KEY = "91e2cba7-bdd8-4f5a-b95c-8365211759cd"

# 직업정보 - 직업정보 (직업 상세: 전망/연봉 등, 추후 활용)
JOB_INFO_URL = "https://www.work24.go.kr/cm/openApi/call/wk/callOpenApiSvcInfo212L01.do"
JOB_INFO_KEY = "91e2cba7-bdd8-4f5a-b95c-8365211759cd"

# 직무정보 - 표준직무기술서 (지식·기술·태도 → GPT 컨텍스트)
DUTY_STD_URL = "https://www.work24.go.kr/cm/openApi/call/wk/callOpenApiSvcInfo215L01.do"
DUTY_STD_KEY = "7d286651-3ed8-4010-be9b-2b9ee90c6ddb"

# 직무정보 - 직무데이터사전 (NCS 능력단위 코드 추출 핵심)
DUTY_DICT_URL = "https://www.work24.go.kr/cm/openApi/call/wk/callOpenApiSvcInfo215L11.do"
DUTY_DICT_KEY = "7d286651-3ed8-4010-be9b-2b9ee90c6ddb"


# ── 유틸 ────────────────────────────────────────────

def _extract_lod_code(url_str: str) -> str:
    """
    LOD URL → 순수 코드 추출
    'http://lod.work.go.kr/task/중분류/_2002' → '2002'
    URL이 아니면 그대로 반환
    """
    if not url_str or "lod.work.go.kr" not in str(url_str):
        return url_str or ""
    match = re.search(r"/_([^/]+)$", str(url_str))
    return match.group(1) if match else url_str


# ── L50: 직업사전 (드롭다운) ─────────────────────────

async def fetch_job_dict_list(keyword: str, display: int = 20) -> List[Dict[str, str]]:
    """
    키워드로 직업 목록 검색 → 드롭다운용
    반환: [{"job_code": "211102", "job_name": "소프트웨어 개발자"}, ...]
    returnType은 XML만 지원하므로 XML 파싱
    """
    import xml.etree.ElementTree as ET

    params = {
        "authKey": JOB_DICT_KEY,
        "returnType": "XML",
        "target": "dJobCD",
        "startPage": "1",
        "display": str(display),
        "srchType": "K",
        "keyword": keyword,
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(JOB_DICT_URL, params=params)
        resp.raise_for_status()

    root = ET.fromstring(resp.text)
    jobs = []
    for item in root.findall(".//dJobList"):
        code = item.findtext("dJobCd") or ""
        name = item.findtext("dJobNm") or ""
        if code and name:
            jobs.append({"job_code": code, "job_name": name})
    return jobs


# ── L01 직업정보: 직업 상세 (전망/연봉, 추후 활용) ──────

async def fetch_job_info_list(keyword: str = "") -> List[Dict[str, str]]:
    """
    직업정보 목록 조회 (전망·연봉 기준 검색 가능)
    반환: [{"job_code": "...", "job_name": "...", "job_category": "..."}, ...]
    추후 드롭다운에서 "직업전망 좋은 직업" 필터 등에 사용
    """
    import xml.etree.ElementTree as ET

    params = {
        "authKey": JOB_INFO_KEY,
        "returnType": "XML",
        "target": "JOBCD",
    }
    if keyword:
        params["srchType"] = "K"
        params["keyword"] = keyword

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(JOB_INFO_URL, params=params)
        resp.raise_for_status()

    root = ET.fromstring(resp.text)
    jobs = []
    for item in root.findall(".//jobList"):
        jobs.append({
            "job_code": item.findtext("jobCd") or "",
            "job_name": item.findtext("jobNm") or "",
            "job_category_code": item.findtext("jobClcd") or "",
            "job_category_name": item.findtext("jobClcdNM") or "",
        })
    return jobs


# ── L01 직무정보: 표준직무기술서 (GPT 스킬 컨텍스트) ────

async def fetch_duty_info(job_cont: str, limit: int = 5) -> dict:
    """표준직무기술서 호출 (기존 함수명 유지 - resume.py에서 호출 중)"""
    params = {
        "authKey": DUTY_STD_KEY,
        "jobCont": job_cont,
        "limit": str(limit),
        "returnType": "JSON",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(DUTY_STD_URL, params=params)
        resp.raise_for_status()
        return resp.json()


def normalize_duty_result(raw: dict) -> list[dict]:
    """표준직무기술서 응답 정규화 (기존 함수명 유지)"""
    result = raw.get("result", {})
    duties = []

    for duty_name, duty_data in result.items():
        ktas = [
            item.get("knwg_tchn_attd_label", "")
            for item in duty_data.get("knwg_tchn_attd", [])
            if item.get("knwg_tchn_attd_label")
        ]
        duties.append({
            "name": duty_name,
            "definition": duty_data.get("ablt_def", ""),
            "big_category": duty_data.get("job_lcfn", ""),
            "middle_category": duty_data.get("job_mcn", ""),
            "small_category": duty_data.get("job_sdvn", ""),
            "skills_and_knowledge": ktas,
        })
    return duties


async def fetch_and_normalize_duties(job_cont: str, limit: int = 5) -> list[dict]:
    """표준직무기술서 호출 + 정규화 (기존 함수명 유지)"""
    raw = await fetch_duty_info(job_cont=job_cont, limit=limit)
    return normalize_duty_result(raw)


# ── L11 직무데이터사전 (NCS 코드 추출 핵심) ─────────────

async def fetch_duty_dict(keyword: str, limit: int = 10) -> dict:
    """직무데이터사전 호출 (NCS 능력단위 코드 추출용)"""
    params = {
        "authKey": DUTY_DICT_KEY,
        "word": keyword,
        "limit": str(limit),
        "returnType": "JSON",
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(DUTY_DICT_URL, params=params)
        resp.raise_for_status()

        ct = (resp.headers.get("content-type") or "").lower()
        if "json" not in ct:
            raise RuntimeError(
                f"L11 non-JSON: status={resp.status_code}, ct={ct}, "
                f"body={resp.text[:200]!r}"
            )
        return resp.json()


def normalize_duty_dict_with_ncs(raw: dict) -> list[dict]:
    """
    L11 응답 → NCS 능력단위 코드 중심 정규화
    실제 확인된 필드 기준 (응답 테스트로 검증됨):
      ablt_unit   → NCS 능력단위 코드 (예: "2002020505")  ← 핵심
      job_sdvn    → NCS 세분류명 (능력단위명으로 활용)
      ablt_def    → NCS 능력단위 정의
      job_lcfn    → NCS 대분류명
      job_lrcl_cd → NCS 대분류코드 (LOD URL → 코드 추출)
      job_mcn     → NCS 중분류명
      job_mlsf_cd → NCS 중분류코드 (LOD URL → 코드 추출)
      job_scfn    → NCS 소분류명
      job_scla_cd → NCS 소분류코드 (LOD URL → 코드 추출)
      job_sdvn_cd → NCS 세분류코드 (LOD URL → 코드 추출)
      knwg_tchn_attd → 지식·기술·태도 리스트
    """
    result = raw.get("result", {})
    duties = []

    for duty_name, duty_data in result.items():
        ktas = [
            item.get("knwg_tchn_attd_label", "")
            for item in duty_data.get("knwg_tchn_attd", [])
            if item.get("knwg_tchn_attd_label")
        ]

        duties.append({
            "duty_name": duty_name,
            "ncs_unit_code": duty_data.get("ablt_unit", ""),           # ← 자격증/훈련 API 입력값
            "ncs_unit_name": duty_data.get("job_sdvn", ""),
            "ncs_definition": duty_data.get("ablt_def", ""),
            "ncs_big_name": duty_data.get("job_lcfn", ""),
            "ncs_big_cd": _extract_lod_code(duty_data.get("job_lrcl_cd", "")),
            "ncs_mid_name": duty_data.get("job_mcn", ""),
            "ncs_mid_cd": _extract_lod_code(duty_data.get("job_mlsf_cd", "")),
            "ncs_small_name": duty_data.get("job_scfn", ""),
            "ncs_small_cd": _extract_lod_code(duty_data.get("job_scla_cd", "")),
            "ncs_detail_cd": _extract_lod_code(duty_data.get("job_sdvn_cd", "")),
            "skills_and_knowledge": ktas,
        })
    return duties


def extract_ncs_codes(duties: list[dict]) -> list[str]:
    """
    normalize_duty_dict_with_ncs 결과 → NCS 코드 리스트 (중복 제거)
    → ncs_client.fetch_qualifications_by_ncs()에 바로 넘기면 됨
    """
    seen = set()
    codes = []
    for d in duties:
        code = d.get("ncs_unit_code", "").strip()
        if code and code not in seen:
            seen.add(code)
            codes.append(code)
    return codes


async def fetch_duty_dict_and_extract_ncs(
    keyword: str, limit: int = 10
) -> Tuple[list[dict], list[str]]:
    """
    L11 호출 + 정규화 + NCS 코드 추출 한 번에
    반환: (duties, ncs_codes)

    사용 예:
        duties, ncs_codes = await fetch_duty_dict_and_extract_ncs("백엔드 개발")
        # ncs_codes → ["2002020505", "1501010105", ...]
        # → ncs_client.fetch_qualifications_by_ncs(ncs_codes[0]) 에 바로 사용
    """
    try:
        raw = await fetch_duty_dict(keyword=keyword, limit=limit)
        duties = normalize_duty_dict_with_ncs(raw)
        ncs_codes = extract_ncs_codes(duties)
        return duties, ncs_codes
    except Exception as e:
        print(f"[work24 L11] fetch failed: {e}")
        return [], []

# 직무명 → NCS 코드 수동 매핑
# L11 키워드 검색 정확도가 낮아서 직접 매핑
# backend/services/work24_client.py 하단 MANUAL_NCS_MAPPING 교체

MANUAL_NCS_MAPPING = {
    # ── IT/소프트웨어 ──
    "백엔드":      ["2001020709", "2001020215", "2001020214", "2001020413", "2001020216"],
    "프론트엔드":  ["0802010420", "0802010416", "0802010415", "2001020709", "2001020215"],
    "풀스택":      ["2001020709", "2001020215", "2001020214", "0802010420", "0802010416"],
    "소프트웨어":  ["2001020709", "2001020215", "2001020214", "2001020413", "2001020216"],
    "개발자":      ["2001020709", "2001020215", "2001020214", "2001020413", "2001020216"],
    "보안":        ["2001020611", "2001020613", "2001020614"],
    "정보보안":    ["2001020611", "2001020613", "2001020614"],
    "네트워크":    ["2002010310", "2002010313", "2002010314", "2001020709", "2001020215"],
    "게임":        ["2001020232", "2001020225", "0803040609"],
    "ui":          ["0802010420", "0802010416", "0802010415", "2001020232", "2001020225"],
    "ux":          ["0802010420", "0802010416", "0802010415", "2001020232", "2001020225"],
    "임베디드":    ["1901080308", "1901080108", "1901080303", "1903080222", "1903080221"],
    "로봇":        ["1903080222", "1903080221", "1903080217", "1901080308", "1901080108"],
    "스마트팩토리":["1511010106", "1511030205", "1511030102", "1503010119", "1503010213"],
    "데이터":      ["0201030315", "0201030303", "0201030312", "2001020709", "2001020215"],
    "ai":          ["2001020709", "2001020215", "2001020214", "2001020413", "2001020216"],
    "인공지능":    ["2001020709", "2001020215", "2001020214", "2001020413", "2001020216"],
    # ── 기계/제조 ──
    "기계":        ["1501010205", "1501020104", "1501020105", "1501020107", "1501020109"],
    "기계설계":    ["1501010205", "1501020104", "1501020105", "1501020107", "1501020109"],
    "제조":        ["1503010106", "1503010104", "1503010102", "1502010204", "1502010302"],
    "설비":        ["1601050311", "2306010123", "1601050111", "1505010304", "1505010307"],
    "용접":        ["1601050001", "1601050002", "1601050302", "1601050101", "1601050206"],
    "금형":        ["1502030403", "1502030208", "1502030106", "1502030401", "1502020101"],
    "자동화":      ["1901080308", "1901080108", "1901080303", "1511010106", "1511030205"],
    # ── 전기/전자 ──
    "전자":        ["1903010305", "1903010306", "1903020112"],
    # ── 건설/토목/건축 ──
    "건설":        ["2306010326", "2306010325", "2306010323", "2306010304", "2306010301"],
    "토목":        ["1403020609", "1403020608", "1403020607"],
    "건축":        ["0802010702", "0802010704", "0802010718", "0802010711", "0802010712"],
    "인테리어":    ["0802010702", "0802010704", "0802010718", "0802010711", "0802010712"],
    # ── 화학/환경 ──
    "화학":        ["1701020201", "1701020105", "1701020104", "1703040108", "1703040112"],
    "환경":        ["2301010302", "2301010305", "2301010103"],
    # ── 식품/조리 ──
    "요리":        ["1301010116", "1301010130", "1301010128", "1301010206", "1301010210"],
    "조리":        ["1301010116", "1301010130", "1301010128", "1301010204", "1301010207"],
    "제과":        ["2102010104", "2102010105", "2102010103", "2102010205", "2102010202"],
    "식품":        ["2101011115", "2101011108", "2101011110", "2101010303", "2101010304"],
    # ── 뷰티/미용 ──
    "미용":        ["1201010109", "1201010111", "1201010112", "1201010227", "1201010221"],
    "헤어":        ["1201010109", "1201010111", "1201010112"],
    "피부":        ["1201010227", "1201010221", "1201010212"],
    "네일":        ["1201010411", "1201010402", "1201010413"],
    "메이크업":    ["1201010326", "1201010312", "1201010319"],
    # ── 안전/소방 ──
    "안전":        ["2306010426", "2306010103", "2306010415", "2306010101", "2306010120"],
    "소방":        ["0502010204", "0502010203", "0502010119", "0502010410", "0502010408"],
    # ── 농업/임업 ──
    "농업":        ["1505010612", "1505010208", "1505010204"],
    "임업":        ["2403010213", "2403010214", "2403010217", "2403020212", "2403020201"],
    # ── 디자인 ──
    "디자인":      ["0802010112", "0802010113", "0802010116", "0802010702", "0802010704"],
    "시각디자인":  ["0802010112", "0802010113", "0802010116"],
    "컬러":        ["0802010805", "0802010806", "0802010807"],
    # ── 사무/경영 ──
    "사무":        ["0202030201", "2001020216", "0202010110"],
    "경영":        ["0202030201", "2001020216", "0202010110"],
    # ── 상담 ──
    "직업상담":    ["0702010146", "0702010145", "0702010140", "0702010121", "0702010119"],
    "상담":        ["0702010146", "0702010145", "0702010140", "0702010121", "0702010119"],
    # ── 조경 ──
    "조경":        ["1405010102", "1405010104", "1405010305", "1405010107", "1405010202"],
}


def get_ncs_codes_by_job_text(target_job: str) -> list[str]:
    """
    희망 직무 텍스트 → NCS 코드 리스트
    L11 API 대신 수동 매핑 사용 (L11 키워드 정확도 낮음)
    매칭 안되면 빈 리스트 반환
    """
    if not target_job:
        return []

    target_lower = target_job.lower().replace(" ", "")
    matched = []

    for keyword, codes in MANUAL_NCS_MAPPING.items():
        if keyword in target_lower:
            for code in codes:
                if code not in matched:
                    matched.append(code)

    return matched
