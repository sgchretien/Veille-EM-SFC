import json
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

import mistralai.workflows as workflows
import mistralai.workflows.plugins.mistralai as workflows_mistralai
from pydantic import BaseModel, Field, ValidationError


class VeilleInput(BaseModel):
    since_days: int = Field(default=7, ge=1, le=31)


class SourceItem(BaseModel):
    title: str
    url: str
    source: str
    published_at: str | None = None
    summary: str
    category: Literal["medical", "social", "legal"]


class BriefingContent(BaseModel):
    title: str
    summary: str
    items: list[SourceItem] = Field(default_factory=list)
    questions_for_professionals: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class BriefingResult(BaseModel):
    id: UUID
    created_at: datetime
    title: str
    content: BriefingContent


AGENT_INSTRUCTIONS = """Tu es l’agent de veille EM/SFC. À partir des articles PubMed fournis et de recherches web, produis un briefing hebdomadaire en français sur la ME/SFC et les évolutions sociales et juridiques françaises. Privilégie PubMed et les sources officielles français : Legifrance, service-public.fr, ameli, CAF et HAS. Ne donne jamais de conseil médical ou juridique personnalisé et ne mentionne aucune donnée personnelle.

Réponds uniquement avec un objet JSON de cette forme :
{
  "title": "titre du briefing",
  "summary": "synthèse en français",
  "items": [
    {
      "title": "titre de la source",
      "url": "https://...",
      "source": "nom de la source",
      "published_at": "date ou null",
      "summary": "résumé court avec lien vers la source",
      "category": "medical, social ou legal"
    }
  ],
  "questions_for_professionals": ["question à valider avec un professionnel"],
  "warnings": ["limite ou avertissement"]
}

Chaque affirmation importante doit être reliée à une URL exacte. N’invente ni date, ni source, ni résultat."""


@workflows.activity(name="veille_pubmed_recent", retry_policy_max_attempts=3)
async def fetch_pubmed_items(mindate: str) -> list[SourceItem]:
    import httpx

    term = '("myalgic encephalomyelitis"[MeSH Terms] OR "chronic fatigue syndrome"[MeSH Terms])'
    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        search_response = await client.get(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
            params={
                "db": "pubmed",
                "term": term,
                "retmode": "json",
                "retmax": 8,
                "sort": "pub date",
                "datetype": "pubdate",
                "mindate": mindate,
            },
        )
        search_response.raise_for_status()
        uids = search_response.json().get("esearchresult", {}).get("idlist", [])
        if not uids:
            return []
        summary_response = await client.get(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi",
            params={"db": "pubmed", "id": ",".join(uids), "retmode": "json"},
        )
        summary_response.raise_for_status()

    result = summary_response.json().get("result", {})
    items: list[SourceItem] = []
    for uid in result.get("uids", []):
        entry = result.get(uid, {})
        title = entry.get("title") or "Article PubMed"
        items.append(
            SourceItem(
                title=title,
                url=f"https://pubmed.ncbi.nlm.nih.gov/{uid}/",
                source="PubMed",
                published_at=entry.get("pubdate"),
                summary=title,
                category="medical",
            )
        )
    return items


def _parse_agent_content(text: str, pubmed_items: list[SourceItem]) -> BriefingContent:
    try:
        content = BriefingContent.model_validate_json(text)
    except ValidationError:
        return BriefingContent(
            title="Veille EM/SFC",
            summary=text,
            items=pubmed_items,
            warnings=["La réponse de l’agent n’était pas au format JSON attendu ; le briefing doit être relu."],
        )
    by_url = {item.url: item for item in [*pubmed_items, *content.items]}
    content.items = list(by_url.values())
    return content


@workflows.activity(name="veille_summarize", retry_policy_max_attempts=1)
async def summarize_with_agent(items: list[SourceItem], since_days: int) -> BriefingContent:
    from mistralai.client import models as mistralai_models

    agent = workflows_mistralai.Agent(
        model="mistral-medium-latest",
        name="veille-em-sfc-summarizer",
        description="Synthétise la veille médicale et sociale/juridique EM/SFC avec sources.",
        instructions=AGENT_INSTRUCTIONS,
        tools=[mistralai_models.WebSearchTool()],
    )
    prompt = json.dumps(
        {
            "since_days": since_days,
            "pubmed_items": [item.model_dump(mode="json") for item in items],
        },
        ensure_ascii=False,
    )
    outputs = await workflows_mistralai.Runner.run(
        agent=agent,
        inputs=prompt,
        session=workflows_mistralai.RemoteSession(),
    )
    text = "\n".join(output.text for output in outputs if isinstance(output, mistralai_models.TextChunk))
    return _parse_agent_content(text, items)


@workflows.activity(name="veille_save_briefing", retry_policy_max_attempts=1)
async def save_briefing(content: BriefingContent, created_at: datetime) -> BriefingResult:
    from db.engine import get_session_maker
    from db.models.briefing import Briefing

    record = Briefing(
        title=content.title,
        payload=content.model_dump(mode="json"),
        created_at=created_at,
    )
    async with get_session_maker()() as session:
        session.add(record)
        await session.commit()
        await session.refresh(record)
    return BriefingResult(
        id=record.id,
        created_at=record.created_at,
        title=record.title,
        content=content,
    )


@workflows.workflow.define(name="veille_em_sfc")
class VeilleEMSFC:
    @workflows.workflow.entrypoint
    async def run(self, data: VeilleInput) -> BriefingResult:
        mindate = (workflows.workflow.now() - timedelta(days=data.since_days)).strftime("%Y/%m/%d")
        items = await fetch_pubmed_items(mindate)
        content = await summarize_with_agent(items, data.since_days)
        return await save_briefing(content, workflows.workflow.now())
