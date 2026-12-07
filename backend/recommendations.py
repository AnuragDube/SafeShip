"""Retrieve curated passages and constrain Groq output to the supplied evidence."""

import asyncio
import json
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from backend.analysis import RULES, Finding

CATALOG = Path(__file__).resolve().parents[1] / "knowledge_base" / "guidance.json"
FIELDS = ("why", "how", "learn", "verify")
MAX_AI_RULES = 5


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    rule_id: str
    source_id: str
    why: str = Field(min_length=1, max_length=500)
    how: str = Field(min_length=1, max_length=500)
    learn: str = Field(min_length=1, max_length=500)
    verify: str = Field(min_length=1, max_length=500)


class ModelReply(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    recommendations: list[Recommendation] = Field(max_length=MAX_AI_RULES)


class GuidanceIndex:
    def __init__(self):
        self.passages = json.loads(CATALOG.read_text(encoding="utf-8"))
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        documents = self.vectorizer.fit_transform(
            [
                " ".join(passage[key] for key in ("title", "keywords", *FIELDS))
                for passage in self.passages
            ]
        )
        self.project = TruncatedSVD(n_components=7, random_state=17)
        self.semantic = normalize(self.project.fit_transform(documents))
        self.documents = documents

    def retrieve(self, query: str, count: int = 3) -> list[dict]:
        words = self.vectorizer.transform([query])
        semantic = normalize(self.project.transform(words))[0]
        scores = (
            0.65 * (self.semantic @ semantic) + 0.35 * (self.documents @ words.T).toarray()[:, 0]
        )
        ranked = sorted(range(len(scores)), key=lambda index: (-scores[index], index))
        return [self.passages[index] for index in ranked[:count]]


def query_for(rule_id: str) -> str:
    rule = RULES[rule_id]
    return " ".join((rule.title, rule.evidence, rule.remediation))


def trusted_payload(rule_ids: list[str], retrieved: dict[str, list[dict]]) -> dict:
    return {
        "findings": [
            {
                "rule_id": rule_id,
                "observation": RULES[rule_id].evidence,
                "sources": [
                    {"source_id": source["id"], **{field: source[field] for field in FIELDS}}
                    for source in retrieved[rule_id]
                ],
            }
            for rule_id in rule_ids
        ]
    }


def validate_selection(item: Recommendation, retrieved: dict[str, list[dict]]) -> bool:
    return any(
        item.source_id == source["id"]
        and all(getattr(item, field) == source[field] for field in FIELDS)
        for source in retrieved.get(item.rule_id, [])
    )


async def generate(
    rule_ids: list[str],
    retrieved: dict[str, list[dict]],
    api_key: str,
    model: str,
    *,
    transport=None,
) -> dict[str, Recommendation]:
    if not api_key or not rule_ids:
        return {}
    try:
        async with (
            asyncio.timeout(8),
            httpx.AsyncClient(
                timeout=7,
                follow_redirects=False,
                trust_env=False,
                transport=transport,
            ) as client,
        ):
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "temperature": 0,
                    "max_completion_tokens": 2000,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                'Return a JSON object with one key "recommendations". For each rule '
                                "select the most applicable supplied source. Each array item must "
                                "include rule_id, source_id, why, how, learn, and verify. Copy the "
                                "four guidance fields verbatim from the selected source. Preserve "
                                "rule order. Do not add claims or invent references."
                            ),
                        },
                        {
                            "role": "user",
                            "content": json.dumps(trusted_payload(rule_ids, retrieved)),
                        },
                    ],
                },
            )
            response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        reply = ModelReply.model_validate_json(content)
        accepted = {}
        seen = set()
        for item in reply.recommendations:
            if item.rule_id in seen:
                accepted.pop(item.rule_id, None)
            elif item.rule_id in rule_ids and validate_selection(item, retrieved):
                accepted[item.rule_id] = item
            seen.add(item.rule_id)
        return accepted
    except (
        TimeoutError,
        httpx.HTTPError,
        ValidationError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ):
        return {}


async def recommend(
    findings: list[Finding],
    index: GuidanceIndex,
    api_key: str = "",
    model: str = "openai/gpt-oss-20b",
    *,
    transport=None,
) -> list[dict]:
    rule_ids = list(dict.fromkeys(item.rule_id for item in findings))
    retrieved = {rule_id: index.retrieve(query_for(rule_id)) for rule_id in rule_ids}
    generated = await generate(
        rule_ids[:MAX_AI_RULES], retrieved, api_key, model, transport=transport
    )
    roadmap = []
    for rule_id in rule_ids:
        sources = retrieved[rule_id]
        selected = generated.get(rule_id)
        source = (
            next(source for source in sources if source["id"] == selected.source_id)
            if selected
            else sources[0]
        )
        rule = RULES[rule_id]
        roadmap.append(
            {
                "rule_id": rule_id,
                "title": rule.title,
                "what": rule.evidence,
                "origin": "ai" if selected else "fallback",
                **{
                    field: getattr(selected, field) if selected else source[field]
                    for field in FIELDS
                },
                "reference": {key: source[key] for key in ("id", "title", "url")},
            }
        )
    return roadmap
