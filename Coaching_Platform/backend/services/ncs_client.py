# backend/services/ncs_client.py (DB 방식으로 완전 교체)
from backend.db.session import SessionLocal
from backend.db.models import NcsQualification

def get_qualifications_by_ncs_code(ncs_code: str) -> list[dict]:
    """
    NCS 코드로 관련 자격증 조회
    L11 ablt_unit("2002020505") → DB ncs_code_numeric 매칭
    정확 매칭 없으면 앞 6자리(소분류) 기준으로 fallback
    """
    db = SessionLocal()
    try:
        # 1차: 정확 매칭
        rows = (
            db.query(NcsQualification)
            .filter(NcsQualification.ncs_code_numeric == ncs_code)
            .limit(10)
            .all()
        )

        # 2차: 앞 6자리 소분류 기준 fallback
        if not rows and len(ncs_code) >= 6:
            prefix = ncs_code[:6]
            rows = (
                db.query(NcsQualification)
                .filter(NcsQualification.ncs_code_numeric.like(f"{prefix}%"))
                .limit(10)
                .all()
            )

        return [
            {
                "qualification_code": r.qualification_code,
                "qualification_name": r.qualification_name,
                "total_hours": r.total_hours,
                "mandatory_hours": r.mandatory_hours,
                "optional_hours": r.optional_hours,
                "exam_org": r.exam_org,
                "ncs_name": r.ncs_name,
                "unit_type_name": r.unit_type_name,
            }
            for r in rows
        ]
    finally:
        db.close()
async def fetch_qualifications_by_ncs(ncs_code: str, **kwargs) -> list[dict]:
    """
    기존 async 함수명 유지 (resume.py 호환)
    내부는 DB 조회로 동작
    """
    return get_qualifications_by_ncs_code(ncs_code)