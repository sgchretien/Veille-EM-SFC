import asyncio
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import mistralai.workflows as workflows
import pytest
from mistralai.workflows.testing import create_test_worker

from worker.workflows import veille
from worker.workflows.veille import BriefingContent, BriefingResult, SourceItem, _parse_agent_content


def _pubmed_item() -> SourceItem:
    return SourceItem(
        title="Article ME/CFS",
        url="https://pubmed.ncbi.nlm.nih.gov/1/",
        source="PubMed",
        published_at="2026-01-01",
        summary="Article ME/CFS",
        category="medical",
    )


def test_parse_agent_content_merges_and_deduplicates_sources() -> None:
    pubmed = _pubmed_item()
    payload = {
        "title": "Veille hebdomadaire",
        "summary": "Synthèse",
        "items": [
            {
                "title": "Article ME/CFS",
                "url": pubmed.url,
                "source": "PubMed",
                "published_at": "2026-01-01",
                "summary": "Article ME/CFS",
                "category": "medical",
            },
            {
                "title": "Actualité officielle",
                "url": "https://www.service-public.fr/actualites",
                "source": "service-public.fr",
                "published_at": None,
                "summary": "Actualité officielle",
                "category": "social",
            },
        ],
        "questions_for_professionals": ["À valider ?"],
        "warnings": [],
    }

    content = _parse_agent_content(json.dumps(payload), [pubmed])

    assert content.title == "Veille hebdomadaire"
    assert len(content.items) == 2
    assert {item.category for item in content.items} == {"medical", "social"}


def test_parse_agent_content_falls_back_when_json_is_invalid() -> None:
    pubmed = _pubmed_item()

    content = _parse_agent_content("réponse non structurée", [pubmed])

    assert content.summary == "réponse non structurée"
    assert content.items == [pubmed]
    assert len(content.warnings) == 1


@pytest.mark.asyncio
async def test_veille_workflow_orchestration(temporal_env) -> None:
    pubmed = _pubmed_item()
    content = BriefingContent(
        title="Veille test",
        summary="Synthèse test",
        items=[pubmed],
        questions_for_professionals=[],
        warnings=[],
    )

    @workflows.activity(name="veille_pubmed_recent")
    async def fake_fetch(mindate: str) -> list[SourceItem]:
        return [pubmed]

    @workflows.activity(name="veille_summarize")
    async def fake_summarize(items: list[SourceItem], since_days: int) -> BriefingContent:
        return content

    @workflows.activity(name="veille_save_briefing")
    async def fake_save(content: BriefingContent, created_at: datetime) -> BriefingResult:
        return BriefingResult(
            id=uuid4(),
            created_at=created_at,
            title=content.title,
            content=content,
        )

    async with create_test_worker(
        temporal_env,
        workflows=[veille.VeilleEMSFC],
        activities=[fake_fetch, fake_summarize, fake_save],
    ):
        handle = await temporal_env.client.start_workflow(
            "veille_em_sfc",
            {"since_days": 7},
            id="test-veille-em-sfc",
            task_queue="test-task-queue",
            execution_timeout=timedelta(seconds=10),
        )
        result = await asyncio.wait_for(handle.result(), timeout=15)

    assert result["title"] == "Veille test"
    assert result["content"]["summary"] == "Synthèse test"
