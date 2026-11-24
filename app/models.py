from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class Todo(Base):
    __tablename__ = "todos"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), default="")
    is_done: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    # срочность: low | normal | high
    priority: Mapped[str] = mapped_column(
        String(10), default="normal", server_default="normal", index=True
    )
    # владелец задачи (sub из Keycloak), у каждого пользователя свой список
    owner_sub: Mapped[str] = mapped_column(
        String(255), default="anonymous", server_default="anonymous", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
