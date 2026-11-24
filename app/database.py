from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # extra="ignore": в .env могут лежать переменные для docker-compose
    # (POSTGRES_USER и т.п.), без этого pydantic падает с "extra forbidden"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+asyncpg://todo_user:todo_pass@localhost:5432/todo_db"
    KEYCLOAK_ENABLED: bool = False
    KEYCLOAK_SERVER_URL: str = "http://localhost:8080"
    KEYCLOAK_REALM: str = "todo-realm"
    KEYCLOAK_CLIENT_ID: str = "todo-client"
    KEYCLOAK_CLIENT_SECRET: str = ""
    SESSION_SECRET: str = "change-me-in-env"


settings = Settings()

engine = create_async_engine(settings.DATABASE_URL, echo=False)
async_session = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with async_session() as session:
        yield session


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # create_all не добавляет колонки в уже существующую таблицу,
        # поэтому донастраиваем старую схему вручную (идемпотентно)
        await conn.execute(text(
            "ALTER TABLE todos ADD COLUMN IF NOT EXISTS "
            "priority VARCHAR(10) NOT NULL DEFAULT 'normal'"))
        await conn.execute(text(
            "ALTER TABLE todos ADD COLUMN IF NOT EXISTS "
            "owner_sub VARCHAR(255) NOT NULL DEFAULT 'anonymous'"))
