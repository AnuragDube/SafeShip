import asyncio
import json

import httpx
import pytest

from backend.analysis import RULES, finding
from backend.recommendations import GuidanceIndex, query_for, recommend


@pytest.fixture(scope="module")
def index():
    return GuidanceIndex()


def test_guidance_retrieval(index):
    for rule_id, rule in RULES.items():
        assert rule.guidance in {row["id"] for row in index.retrieve(query_for(rule_id))}


@pytest.mark.parametrize("provider", ["valid", "unsupported", "duplicate", "error", "malformed"])
def test_constrained_recommendation_and_fallback(index, provider):
    def groq(request):
        assert request.url.host == "api.groq.com"
        posted = request.content
        assert b"server-canary.py" not in posted
        trusted = json.loads(json.loads(posted)["messages"][1]["content"])
        source = trusted["findings"][0]["sources"][0]
        item = {"rule_id": "SEC001", **source}
        if provider == "unsupported":
            item["why"] = "An unsupported claim."
        if provider == "error":
            return httpx.Response(503)
        items = [item, item] if provider == "duplicate" else [item]
        content = "oops" if provider == "malformed" else json.dumps({"recommendations": items})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    result = asyncio.run(
        recommend(
            [finding("SEC001", "server-canary.py", 2)],
            index,
            "example",
            transport=httpx.MockTransport(groq),
        )
    )
    assert len(result) == 1
    assert result[0]["origin"] == ("ai" if provider == "valid" else "fallback")
    assert result[0]["reference"]["id"] == "secrets"
    assert "unsupported claim" not in repr(result)
