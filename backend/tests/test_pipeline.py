import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.pipeline import llm_client, search, verify
from app.pipeline.ingest import validate_public_url
from app.pipeline.ranker import rank_and_label, source_tier

client = TestClient(app)


def test_gemini_request_includes_configured_thinking_level(monkeypatch):
    captured = {}
    class FakeResponse:
        def raise_for_status(self): pass
        def json(self): return {"candidates":[{"content":{"parts":[{"text":"{\"ok\":true}"}]}}]}
    class FakeClient:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return FakeResponse()
    monkeypatch.setattr(settings := llm_client.settings, "llm_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "test-only-key")
    monkeypatch.setattr(settings, "gemini_model", "gemini-3.8-flash")
    monkeypatch.setattr(settings, "gemini_thinking_level", "LOW")
    monkeypatch.setattr(llm_client.httpx, "AsyncClient", FakeClient)
    result = asyncio.run(llm_client._json_completion("test prompt"))
    assert result == {"ok":True}
    assert captured["json"]["generationConfig"]["thinkingConfig"] == {"thinkingLevel":"LOW"}
    assert captured["url"].endswith("/models/gemini-3.8-flash:generateContent")


def test_health_contract():
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert set(body["providers"]) == {"llm", "factcheck_api", "web_search", "wikipedia"}


@pytest.mark.parametrize("url", ["file:///etc/passwd", "http://localhost/", "http://127.0.0.1/", "http://192.168.1.4/", "http://[::1]/"])
def test_blocks_unsafe_urls(url):
    with pytest.raises(ValueError): validate_public_url(url)


def test_allows_public_ip():
    assert validate_public_url("https://8.8.8.8/") == "https://8.8.8.8/"


def test_ddg_href_normalized(monkeypatch):
    class FakeDDGS:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def text(self, query, max_results): return [{"title":"Example", "href":"https://example.com/fact", "body":"snippet"}]
    monkeypatch.setattr(search, "DDGS", FakeDDGS)
    results = asyncio.run(search._ddg("query"))
    assert results[0]["url"] == "https://example.com/fact"


def test_ddg_relative_href_is_absolute(monkeypatch):
    class FakeDDGS:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def text(self, query, max_results): return [{"title":"Redirect", "href":"/go/v1/token", "body":"snippet"}]
    monkeypatch.setattr(search, "DDGS", FakeDDGS)
    assert asyncio.run(search._ddg("query"))[0]["url"] == "https://duckduckgo.com/go/v1/token"


def test_ddgs_uses_separate_search_timeout(monkeypatch):
    seen = []
    class FakeDDGS:
        def __init__(self, timeout): seen.append(timeout)
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def text(self, query, max_results): return []
    monkeypatch.setattr(search, "DDGS", FakeDDGS)
    monkeypatch.setattr(search.settings, "search_timeout_seconds", 4.8)
    assert asyncio.run(search._ddg("query")) == []
    assert seen == [4]


def test_ddgs_hard_deadline_falls_back(monkeypatch):
    import time
    class SlowDDGS:
        def __init__(self, timeout): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def text(self, query, max_results):
            time.sleep(0.05)
            return [{"title":"late", "href":"https://example.org/late"}]
    monkeypatch.setattr(search, "DDGS", SlowDDGS)
    monkeypatch.setattr(search.settings, "search_timeout_seconds", 0.01)
    warnings=[]
    assert asyncio.run(search._ddg("slow query", warnings)) == []
    assert any("exceeded 0.01s" in item for item in warnings)


def test_diversity_factcheck_and_tiers(monkeypatch):
    async def neutral(claim, evidence):
        return {"verdict":"Unverified", "confidence":5, "reasoning":"Source S1 is inconclusive.", "stances":[{"id":"S1", "stance":"neutral"}]}
    monkeypatch.setattr(verify, "verify_with_llm", neutral)
    items = [{"provider":"ddgs", "url":f"https://news{i}.example/a", "title":str(i)} for i in range(5)]
    items += [{"provider":"wikipedia", "url":"https://en.wikipedia.org/wiki/Test", "body":"test"}, {"provider":"factcheck_api", "url":"https://snopes.com/fact-check/a", "fact_check":{"publisher":{"name":"Snopes"},"title":"Review title","textualRating":"False"}, "title":"Review title"}]
    ranked = rank_and_label(items)
    assert {x["provider"] for x in ranked} == {"ddgs", "wikipedia", "factcheck_api"}
    factcheck = next(x for x in ranked if x["provider"] == "factcheck_api")
    factcheck["id"] = "S1"
    result = asyncio.run(verify.verify_claim("Test claim has a fact", [factcheck]))
    assert result["fact_checks"][0] == {"publisher":"Snopes", "title":"Review title", "rating":"False", "url":"https://snopes.com/fact-check/a"}


def test_source_tier_priority_within_provider():
    ranked = rank_and_label([
        {"provider":"ddgs", "url":"https://reddit.com/r/a", "title":"low"},
        {"provider":"ddgs", "url":"https://news.example.org/a", "title":"medium"},
        {"provider":"ddgs", "url":"https://reuters.com/a", "title":"high"},
        {"provider":"ddgs", "url":"https://odd.example/a", "title":"unknown"},
    ])
    assert [x["source_tier"] for x in ranked] == ["high", "medium", "unknown", "low"]


def test_malformed_factcheck_record_is_ignored(monkeypatch):
    async def neutral(claim, evidence):
        return {"verdict":"Unverified", "confidence":5, "reasoning":"Source S1 is inconclusive.", "stances":[{"id":"S1","stance":"neutral"}]}
    monkeypatch.setattr(verify, "verify_with_llm", neutral)
    malformed = {"id":"S1", "url":"https://example.org/check", "title":"Review", "snippet":"text", "source_tier":"medium", "fact_check":{"publisher":"not-an-object", "title":[], "textualRating":42}}
    result = asyncio.run(verify.verify_claim("Claim", [malformed]))
    assert result["fact_checks"] == [{"publisher":"Unknown publisher", "title":"Review", "rating":"", "url":"https://example.org/check"}]
    malformed["url"] = "javascript:alert(1)"
    assert verify._fact_check(malformed) is None


def test_warning_deduplication_preserves_order():
    from app.main import dedupe_warnings
    assert dedupe_warnings(["Wikipedia 403", "DDGS rate limited", "Wikipedia 403"]) == ["Wikipedia 403", "DDGS rate limited"]


def test_claim_queries_run_concurrently(monkeypatch, tmp_path):
    import app.main as main
    from app import cache
    monkeypatch.setattr(cache.settings, "database_path", str(tmp_path / "parallel.sqlite"))
    async def fake_extract(text, max_claims, warnings):
        return ([{"claim":"A stable test claim is factual.", "queries":["q1","q2","q3"]}], [])
    active = 0
    max_active = 0
    async def fake_search(query, warnings):
        nonlocal active, max_active
        active += 1
        max_active = max(max_active, active)
        await asyncio.sleep(0.02)
        active -= 1
        return []
    monkeypatch.setattr(main, "extract_claims", fake_extract)
    monkeypatch.setattr(main, "search_claim", fake_search)
    response = client.post("/api/check", json={"input_type":"text", "content":"A test sentence.", "options":{"force_refresh":True}})
    assert response.status_code == 200
    assert max_active == 3


@pytest.mark.parametrize("url,tier", [("https://reuters.com.evil.example/x", "unknown"), ("https://sub.reuters.com/x", "high"), ("https://theonion.com/x", "low"), ("https://reddit.com/r/x", "low"), ("https://wikipedia.org/wiki/X", "medium")])
def test_source_tier_edges(url, tier):
    assert source_tier(url) == tier


def test_expired_cache_ignored(monkeypatch, tmp_path):
    from app import cache
    db = tmp_path / "cache.sqlite"
    monkeypatch.setattr(cache.settings, "database_path", str(db))
    monkeypatch.setattr(cache.settings, "cache_ttl_seconds", 10)
    result = {"id":"old", "created_at":(datetime.now(timezone.utc)-timedelta(seconds=30)).isoformat(), "input_summary":"old"}
    cache.save(result, "key", "text")
    assert cache.get_cached("key") is None


def test_unknown_llm_id_falls_back_unverified(monkeypatch):
    async def bad(*args):
        return {"verdict":"Refuted", "confidence":99, "reasoning":"Source S88 proves it", "stances":[]}
    monkeypatch.setattr(verify, "verify_with_llm", bad)
    warnings = []
    evidence = [{"id":"S1", "url":"https://example.org/a", "snippet":"text", "source_tier":"medium"}]
    result = asyncio.run(verify.verify_claim("Claim here", evidence, warnings))
    assert result["verdict"] == "Unverified"
    assert warnings and "rejected" in warnings[0]


def test_no_evidence_is_unverified():
    result = asyncio.run(verify.verify_claim("Claim", []))
    assert result["verdict"] == "Unverified"


def test_check_schema_and_opinion_skip(monkeypatch, tmp_path):
    from app import cache
    import app.main as main
    monkeypatch.setattr(cache.settings, "database_path", str(tmp_path / "test.sqlite3"))
    async def fake_search(claim, warnings): return []
    monkeypatch.setattr(main, "search_claim", fake_search)
    response = client.post("/api/check", json={"input_type":"text", "content":"In my opinion, this is beautiful. The Moon is made of cheese.", "options":{"force_refresh":True}})
    assert response.status_code == 200, response.text
    body = response.json()
    assert {"id","cached","created_at","input_summary","overall_verdict","overall_confidence","skipped_opinions","processing_ms","claims","warnings"} <= body.keys()
    assert body["overall_verdict"] == "Unverified"
    assert body["skipped_opinions"]
