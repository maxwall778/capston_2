from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine

# 비동기 (FastAPI 라우터용)
ASYNC_DATABASE_URL = "postgresql+asyncpg://cpadmin:Z466466z!@cp-db.chycwqs6oai8.ap-northeast-2.rds.amazonaws.com:5432/cp"

engine = create_async_engine(ASYNC_DATABASE_URL, echo=True)

AsyncSessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

# 동기 (ncs_client, scripts용)
SYNC_DATABASE_URL = "postgresql+psycopg2://cpadmin:Z466466z!@cp-db.chycwqs6oai8.ap-northeast-2.rds.amazonaws.com:5432/cp"

sync_engine = create_engine(SYNC_DATABASE_URL, echo=True)

SessionLocal = sessionmaker(
    bind=sync_engine,
    autocommit=False,
    autoflush=False,
)
