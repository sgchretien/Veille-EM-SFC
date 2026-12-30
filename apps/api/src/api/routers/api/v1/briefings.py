from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel
from sqlmodel import select

from db.engine import get_session_maker
from db.models.briefing import Briefing
from worker.workflows.veille import VeilleEMSFC, VeilleInput
from mistralai_capabilities.workflows.client import start_workflow

router = APIRouter()


class BriefingResponse(BaseModel):
    id: UUID
    created_at: datetime
    title: str
    content: dict[str, Any]


class RunResponse(BaseModel):
    execution_id: str


@router.get("", operation_id="list_briefings", summary="Liste les briefings de veille")
async def list_briefings() -> list[BriefingResponse]:
    async with get_session_maker()() as session:
        result = await session.execute(
            select(Briefing).order_by(Briefing.created_at.desc()).limit(20)
        )
        records = result.scalars().all()
    return [
        BriefingResponse(
            id=record.id,
            created_at=record.created_at,
            title=record.title,
            content=record.payload,
        )
        for record in records
    ]


@router.post(
    "/run",
    operation_id="run_briefing",
    summary="Lance une veille EM/SFC à la demande",
    status_code=202,
)
async def run_briefing() -> RunResponse:
    run = await start_workflow(
        VeilleEMSFC,
        VeilleInput(since_days=7),
        wait_for_result=False,
    )
    return RunResponse(execution_id=run.execution_id)
