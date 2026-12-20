import asyncio
import html
import time
from urllib.parse import quote, urljoin

import httpx
from ddgs import DDGS

from app.config import settings

_SEARCH_CACHE: dict[str, tuple[float, list[dict]]] = {}
_SEARCH_CACHE_TTL = 300.0
_HTTP_CLIENT: httpx.AsyncClient | None = None
_HTTP_CLIENT_LOOP: asyncio.AbstractEventLoop | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _HTTP_CLIENT, _HTTP_CLIENT_LOOP
    loop = asyncio.get_running_loop()
    if _HTTP_CLIENT is None or _HTTP_CLIENT.is_closed or _HTTP_CLIENT_LOOP is not loop:
        _HTTP_CLIENT = httpx.AsyncClient(
            timeout=settings.search_timeout_seconds,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
        _HTTP_CLIENT_LOOP = loop
    return _HTTP_CLIENT


async def _ddg(query: str, warnings: list[str] | None = None) -> list[dict]:
    def run():
        with DDGS(timeout=max(1, int(settings.search_timeout_seconds))) as ddgs:
            return list(ddgs.text(query, max_results=5))
    async def run_with_deadline(limit: float):
        return await asyncio.wait_for(asyncio.to_thread(run), timeout=limit)
    started = time.perf_counter()
    try:
        results = await run_with_deadline(settings.search_timeout_seconds)
    except asyncio.TimeoutError:
        if warnings is not None:
            warnings.append(f"DDGS search exceeded {settings.search_timeout_seconds:g}s; continuing with remaining sources.")
        return []
    except Exception as exc:
        message = str(exc).strip()
        if "no results found" in message.lower():
            return []
        elapsed = time.perf_counter() - started
        if elapsed >= 1.5:
            if warnings is not None:
                detail = f" ({message[:100]})" if message else ""
                warnings.append(f"DDGS search unavailable or rate-limited: {type(exc).__name__}{detail}; continuing with remaining sources.")
            return []
        try:
            await asyncio.sleep(0.2)
            results = await run_with_deadline(min(settings.search_timeout_seconds, 3.0))
        except asyncio.TimeoutError:
            if warnings is not None:
                warnings.append(f"DDGS retry exceeded {min(settings.search_timeout_seconds, 3.0):g}s; continuing with remaining sources.")
            return []
        except Exception as retry_exc:
            retry_msg = str(retry_exc).strip()
            if "no results found" in retry_msg.lower():
                return []
            if warnings is not None:
                detail = f" ({retry_msg[:100]})" if retry_msg else ""
                warnings.append(f"DDGS search unavailable or rate-limited: {type(retry_exc).__name__}{detail}; continuing with remaining sources.")
            return []
    normalized = []
    for item in results:
        link = item.get("url") or item.get("href")
        if link:
            normalized.append({**item, "url": urljoin("https://duckduckgo.com/", link), "provider": "ddgs"})
    return normalized


async def _wiki(query: str, warnings: list[str] | None = None) -> list[dict]:
    try:
        client = _get_http_client()
        response = await client.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": 3},
            headers={"User-Agent": "AILabFactChecker/1.0 (educational project; https://www.mediawiki.org/wiki/API:Etiquette)"},
            timeout=settings.search_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json().get("query", {}).get("search", [])
        return [{"title": x["title"], "url": "https://en.wikipedia.org/wiki/" + quote(x["title"].replace(" ", "_")), "body": html.unescape(x.get("snippet", "").replace("<span class=\"searchmatch\">", "").replace("</span>", "")), "provider": "wikipedia"} for x in data]
    except httpx.HTTPStatusError as exc:
        if warnings is not None:
            response = exc.response
            retry_after = response.headers.get("retry-after")
            suffix = f"; retry-after={retry_after}" if retry_after else ""
            warnings.append(f"Wikipedia search unavailable: HTTP {response.status_code} {response.reason_phrase}{suffix}; continuing with remaining sources.")
        return []
    except Exception as exc:
        if warnings is not None: warnings.append(f"Wikipedia search unavailable: {type(exc).__name__}.")
        return []


async def _factcheck(query: str, warnings: list[str] | None = None) -> list[dict]:
    if not settings.google_fact_check_api_key: return []
    try:
        client = _get_http_client()
        response = await client.get(
            "https://factchecktools.googleapis.com/v1alpha1/claims:search",
            params={"query": query, "key": settings.google_fact_check_api_key},
            timeout=settings.search_timeout_seconds,
        )
        response.raise_for_status()
        results = []
        for item in response.json().get("claims", []):
            for review in item.get("claimReview", []):
                results.append({"title": review.get("title") or item.get("text", "Fact check"), "url": review.get("url"), "body": f"{review.get('publisher', {}).get('name','Fact checker')}: {review.get('textualRating','')}", "fact_check": review, "provider": "factcheck_api"})
        return results
    except Exception as exc:
        if warnings is not None: warnings.append(f"Google Fact Check search unavailable or rate-limited: {type(exc).__name__}.")
        return []


async def search_claim(query: str, warnings: list[str] | None = None) -> list[dict]:
    cache_key = " ".join(query.lower().split())
    now = time.monotonic()
    cached = _SEARCH_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _SEARCH_CACHE_TTL:
        return list(cached[1])
    ddg_task = asyncio.create_task(_ddg(query, warnings))
    wiki_task = asyncio.create_task(_wiki(query, warnings))
    fc_task = asyncio.create_task(_factcheck(query, warnings))
    wiki_res, fc_res = await asyncio.gather(wiki_task, fc_task)
    # Give DDGS a fast grace window when Wikipedia/Fact Check already returned results;
    # otherwise wait up to the full deadline so obscure/recent claims still get web search.
    base_results = [*fc_res, *wiki_res]
    grace = min(settings.search_timeout_seconds, 3.0) if len(base_results) >= 2 else settings.search_timeout_seconds
    ddg_res: list[dict] = []
    if ddg_task.done():
        ddg_res = ddg_task.result()
    else:
        try:
            ddg_res = await asyncio.wait_for(asyncio.shield(ddg_task), timeout=grace)
        except asyncio.TimeoutError:
            ddg_task.cancel()
            ddg_res = []
    combined = [*ddg_res, *wiki_res, *fc_res]
    if combined:
        if len(_SEARCH_CACHE) > 250:
            _SEARCH_CACHE.clear()
        _SEARCH_CACHE[cache_key] = (now, combined)
    return combined
