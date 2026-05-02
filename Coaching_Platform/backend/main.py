from dotenv import load_dotenv
import os
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"), override=True)
from fastapi import FastAPI
from fastapi import FastAPI, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware
from backend.routers import resume, auth
from backend.routers.dashboard import router as dashboard_router
from backend.routers import question
from fastapi.staticfiles import StaticFiles
# career 이용하기위한 import
from backend.routers import career_router



#업로드 크기 20MB 제한 미들웨어 추가
MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20MB

class LimitUploadSize(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH"):
            cl = request.headers.get("content-length")
            if cl is not None and int(cl) > MAX_UPLOAD_BYTES:
                return Response(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        return await call_next(request)

app = FastAPI()
app.add_middleware(LimitUploadSize)

# 라우터 등록
app.include_router(resume.router)
app.include_router(auth.router)
app.include_router(dashboard_router)
app.include_router(question.router)
# career 라우터 등록
app.include_router(career_router.router)


app.mount("/static", StaticFiles(directory="frontend"), name="static")

@app.get("/")
def root():
    return {"message": "AI 취업 코치 API 서버 동작 중!"}


