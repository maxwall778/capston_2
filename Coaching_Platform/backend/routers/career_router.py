from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.session import get_db
from backend.services.career_service import get_career_recommendation


# /career 하위 경로를 묶는 FastAPI 라우터
router = APIRouter(prefix="/career", tags=["career"])


class CareerRecommendRequest(BaseModel):
    # 요청 body:
    # {
    #   "user_id": "string"
    # }
    user_id: str


@router.post("/recommend")
async def recommend_career(
    payload: CareerRecommendRequest,
    db: AsyncSession = Depends(get_db),
):
    # 라우터는 요청을 받고 service 함수에 전달만 한다.
    # 실제 DB 조회와 GPT 호출 로직은 service 파일에서 처리한다.
    return await get_career_recommendation(db=db, user_id=payload.user_id)