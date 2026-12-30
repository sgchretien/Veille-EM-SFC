from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Briefing(SQLModel, table=True):
    __tablename__ = "briefings"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), nullable=False)
    title: str = Field(nullable=False)
    payload: dict = Field(sa_column=Column(JSON, nullable=False))
