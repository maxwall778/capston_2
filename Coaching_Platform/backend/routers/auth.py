from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession  
from sqlalchemy import select
from backend.schemas.auth import SignupRequest, TokenResponse
from backend.db.session import get_db
from backend.db.models import User
from backend.core.security import create_access_token, decode_token, verify_password, hash_password

router = APIRouter(prefix="/auth", tags=["auth"])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


@router.post("/signup")
async def signup(payload: SignupRequest, db: AsyncSession = Depends(get_db)):
    if not (1 <= len(payload.user_id) <= 15):
        raise HTTPException(status_code=400, detail="user_id는 1~15자여야 합니다.")
    if len(payload.password.encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="비밀번호는 72바이트를 초과할 수 없습니다.")
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="비밀번호는 8자 이상이어야 합니다.")

    result = await db.execute(select(User).where(User.user_id == payload.user_id))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="이미 존재하는 user_id입니다.")

    result = await db.execute(select(User).where(User.email == payload.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="이미 사용 중인 email입니다.")

    new_user = User(
        user_id=payload.user_id,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        username=payload.username,
        major=getattr(payload, "major", None),
        grade=getattr(payload, "grade", None),
        target_job=getattr(payload, "target_job", None),
        experience_level=getattr(payload, "experience_level", None),
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return {"user_id": new_user.user_id, "email": new_user.email}


@router.post("/token")
async def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.user_id == form_data.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect user_id or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
  
    token = create_access_token(sub=user.user_id)
    return TokenResponse(access_token=token)


@router.get("/me")
async def me(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)):
    user_id = decode_token(token)
    result = await db.execute(select(User).where(User.user_id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user_id": user.user_id, "email": user.email, "username": user.username}