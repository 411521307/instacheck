import asyncio
import re
import time
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from app import cache
from app.config import settings
from app.pipeline.ingest import ingest
from app.pipeline.llm_client import extract_claims, provider_status
from app.pipeline.ranker import rank_and_label
from app.pipeline.scam import analyze_scam, decide_smart_route
from app.pipeline.search import search_claim
from app.pipeline.verify import investigate_claim, verify_claim
from app.security import access_control_enabled, login as authenticate_login, require_access
from app.schemas import (
    CheckRequest, CheckResult, HistoryItem,
    InvestigateRequest, InvestigateResult,
    ScamCheckRequest, ScamCheckResult,
    SmartCheckRequest, SmartCheckResult,
    AccessLoginRequest, AccessSessionResponse, AccessTokenResponse,
)

app = FastAPI(title="AI Lab Fact & Scam Checker", version="0.4.0")
_configured_origins = [origin.strip() for origin in settings.cors_allowed_origins.split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_configured_origins, allow_origin_regex=r"(http://localhost(:\d+)?|http://127\.0\.0\.1(:\d+)?|chrome-extension://.*)", allow_credentials=False, allow_methods=["*"], allow_headers=["*"])


def dedupe_warnings(warnings: list[str]) -> list[str]:
    return list(dict.fromkeys(warnings))


def clean_summary(text: str, max_len: int = 240) -> str:
    # Strip markdown table pipes/separators (e.g., Wikipedia infoboxes) for cleaner previews.
    cleaned = re.sub(r"\|[-:\s|]+\|", " ", text)
    cleaned = re.sub(r"\|+", " ", cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned[:max_len]


@app.get("/api/health")
async def health():
    llm = provider_status()
    return {"status":"ok", "access_control":{"enabled":access_control_enabled()}, "providers":{"llm":llm, "factcheck_api":{"enabled":bool(settings.google_fact_check_api_key), **({} if settings.google_fact_check_api_key else {"reason":"missing_key"})}, "web_search":{"enabled":True,"provider":"ddgs"}, "wikipedia":{"enabled":True}}}


@app.post("/api/auth/login", response_model=AccessTokenResponse)
async def auth_login(body: AccessLoginRequest, request: Request):
    token, ttl = authenticate_login(body.password, request)
    return {"access_token": token, "expires_in": ttl}


@app.get("/api/auth/session", response_model=AccessSessionResponse)
async def auth_session(auth: dict | None = Depends(require_access)):
    return {"enabled":access_control_enabled(), "authenticated":True, "expires_at":auth.get("exp") if auth else None}


_FAST_OPINION_MARKERS = (
    "i think", "in my opinion", "i feel", "i believe", "should be", "best ", "worst ",
    "beautiful", "terrible", "ugly", "amazing", "awesome", "satire", "breaking:", "onion",
)


def _fast_single_claim(input_type: str, text: str, max_claims: int) -> list[dict] | None:
    if input_type == "url" or len(text) > 220 or len(text) < 12 or "?" in text:
        return None
    if max_claims != 1 and len(re.findall(r"[.!]\s+\S", text)) > 0:
        return None
    if len(re.findall(r"[.!]\s+\S", text)) > 0:
        return None
    lower = text.lower()
    if any(marker in lower for marker in _FAST_OPINION_MARKERS):
        return None
    return [{"claim": text, "queries": [text]}]


@app.post("/api/check", response_model=CheckResult)
async def check(request: CheckRequest, _auth: dict | None = Depends(require_access)):
    started = time.perf_counter()
    raw = str(request.source_url) if request.input_type == "url" and request.source_url else request.content
    if request.input_type == "url" and not request.source_url:
        raw = request.content
    key = cache.cache_key(request.input_type, raw, request.options.max_claims)
    if not request.options.force_refresh:
        cached = cache.get_cached(key)
        if cached:
            cached["cached"] = True
            return cached
    try:
        text, warnings = await ingest(request.input_type, raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    fast_claims = _fast_single_claim(request.input_type, text, request.options.max_claims) if request.options.max_claims == 1 or request.input_type == "selection" else None
    if fast_claims:
        claims, skipped = fast_claims, []
    else:
        claims, skipped = await extract_claims(text, request.options.max_claims, warnings)
    sem = asyncio.Semaphore(3)

    async def process_claim(item: dict) -> dict:
        async with sem:
            claim = item["claim"]
            queries = item.get("queries") or [claim]
            groups = await asyncio.gather(*(search_claim(query, warnings) for query in queries[:3]))
            found = [source for group in groups for source in group]
            evidence = rank_and_label(found, limit=5, max_per_domain=2)
            return await verify_claim(claim, evidence, warnings)

    results = list(await asyncio.gather(*(process_claim(item) for item in claims))) if claims else []
    if results:
        verdicts = {r["verdict"] for r in results}
        overall = next(iter(verdicts)) if len(verdicts) == 1 else "Mixed"
        if overall == "Mixed":
            decided = [r["confidence"] for r in results if r["verdict"] != "Unverified"]
            confidence = round(sum(decided) / len(decided)) if decided else round(sum(r["confidence"] for r in results) / len(results))
            details = "; ".join(f"{r['verdict']}: {r['claim']}" for r in results)
            warnings.append(f"Claims have differing verdicts; overall Mixed preserves that uncertainty. {details}")
        else:
            confidence = round(sum(r["confidence"] for r in results) / len(results))
    else:
        overall, confidence = "Unverified", 5
        if not skipped: warnings.append("No checkable factual claims were identified.")
    warnings = dedupe_warnings(warnings)
    result = {"id":str(uuid4()), "cached":False, "created_at":datetime.now(timezone.utc).isoformat().replace("+00:00","Z"), "input_summary":clean_summary(text), "overall_verdict":overall, "overall_confidence":confidence, "skipped_opinions":skipped, "processing_ms":round((time.perf_counter()-started)*1000), "claims":results, "warnings":warnings}
    cache.save(result, key, request.input_type)
    return result


@app.post("/api/investigate", response_model=InvestigateResult)
async def investigate(request: InvestigateRequest, _auth: dict | None = Depends(require_access)):
    started = time.perf_counter()
    warnings: list[str] = []
    claim = " ".join(request.claim.split())
    queries = [claim, f"{claim} fact check official"]
    groups = await asyncio.gather(*(search_claim(query, warnings) for query in queries))
    found = [source for group in groups for source in group]
    evidence = rank_and_label(found, limit=4, max_per_domain=1)
    result = await investigate_claim(claim, evidence, request.previous_summary, warnings)
    result["processing_ms"] = round((time.perf_counter() - started) * 1000)
    result["warnings"] = dedupe_warnings(warnings)
    return result


@app.post("/api/scam-check", response_model=ScamCheckResult)
async def scam_check(request: ScamCheckRequest, _auth: dict | None = Depends(require_access)):
    return await analyze_scam(request.content, request.official_reference, request.mode)


@app.post("/api/smart-check", response_model=SmartCheckResult)
async def smart_check(request: SmartCheckRequest, _auth: dict | None = Depends(require_access)):
    kind, mode = decide_smart_route(request.content, request.official_reference)
    if kind == "scam":
        scam_res = await analyze_scam(request.content, request.official_reference, mode)
        return {"kind": "scam", "fact_result": None, "scam_result": scam_res}
    fact_req = CheckRequest(
        input_type=mode,  # "url" or "text"
        content=request.content,
        source_url=request.source_url if mode == "text" else request.content,
        options={"max_claims": request.max_claims, "force_refresh": request.force_refresh},
    )
    fact_res = await check(fact_req)
    return {"kind": "fact", "fact_result": fact_res, "scam_result": None}


@app.get("/api/history", response_model=list[HistoryItem])
async def get_history(limit: int = Query(default=20, ge=1, le=100), _auth: dict | None = Depends(require_access)):
    return cache.history(limit)


@app.get("/api/checks/{check_id}", response_model=CheckResult)
async def get_check(check_id: str, _auth: dict | None = Depends(require_access)):
    result = cache.get_check(check_id)
    if not result: raise HTTPException(status_code=404, detail="Check not found")
    return result
