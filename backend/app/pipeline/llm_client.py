"""Small async Gemini/Groq JSON adapter with a conservative no-key fallback."""
import asyncio
import json
import re

import httpx

from app.config import settings

_LLM_CLIENT: httpx.AsyncClient | None = None
_LLM_CLIENT_LOOP: asyncio.AbstractEventLoop | None = None


def _get_llm_client() -> httpx.AsyncClient:
    global _LLM_CLIENT, _LLM_CLIENT_LOOP
    loop = asyncio.get_running_loop()
    if _LLM_CLIENT is None or _LLM_CLIENT.is_closed or _LLM_CLIENT_LOOP is not loop:
        _LLM_CLIENT = httpx.AsyncClient(
            timeout=settings.request_timeout_seconds,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )
        _LLM_CLIENT_LOOP = loop
    return _LLM_CLIENT


def provider_status() -> dict:
    requested = settings.llm_provider.lower()
    if requested == "gemini" and settings.gemini_api_key: return {"enabled": True, "provider": "gemini"}
    if requested == "groq" and settings.groq_api_key: return {"enabled": True, "provider": "groq"}
    return {"enabled": True, "provider": "mock"}


def _provider() -> tuple[str, str] | None:
    status = provider_status()
    return (status["provider"], status["provider"]) if status["provider"] in {"gemini", "groq"} else None


async def _json_completion(prompt: str) -> dict:
    selected = _provider()
    if not selected: raise RuntimeError("No remote LLM provider is configured")
    provider = selected[0]
    client = _get_llm_client()
    if provider == "gemini":
        payload = {"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"responseMimeType":"application/json","temperature":0.1}}
        if settings.gemini_thinking_level:
            payload["generationConfig"]["thinkingConfig"] = {"thinkingLevel":settings.gemini_thinking_level}
        response = await client.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent",
            params={"key":settings.gemini_api_key},
            json=payload,
            timeout=settings.request_timeout_seconds,
        )
        response.raise_for_status()
        text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
    else:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization":f"Bearer {settings.groq_api_key}"},
            json={"model":settings.groq_model,"temperature":0.1,"response_format":{"type":"json_object"},"messages":[{"role":"user","content":prompt}]},
            timeout=settings.request_timeout_seconds,
        )
        response.raise_for_status()
        text = response.json()["choices"][0]["message"]["content"]
    data = json.loads(text)
    if not isinstance(data, dict): raise ValueError("LLM response must be a JSON object")
    return data


def mock_claims(text: str, max_claims: int) -> tuple[list[dict], list[str]]:
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 15]
    claims, skipped = [], []
    for sentence in sentences:
        if any(x in sentence.lower() for x in ("i think", "in my opinion", "should be", "beautiful", "terrible", "satire")):
            skipped.append(sentence)
        elif re.search(r"\b(is|are|was|were|has|have|did|does|causes|caused|contains|founded|born|located)\b", sentence.lower()):
            claims.append({"claim":sentence[:500], "queries":[sentence[:240]]})
        if len(claims) >= max_claims: break
    return claims, skipped


async def extract_claims(text: str, max_claims: int, warnings: list[str]) -> tuple[list[dict], list[str]]:
    if not _provider(): return mock_claims(text, max_claims)
    prompt = (
        "Extract only objective, verifiable, atomic factual claims from INPUT. "
        "Put ALL subjective opinions, value judgments (e.g., 'best ever', 'worst', 'beautiful', 'greatest', 'should'), jokes, and satire into skipped_opinions instead of claims. "
        "For compound statements with a true part and an exaggerated/questionable part, keep the full claim accurate to check or split into atomic claims. "
        "Return JSON {claims:[{claim:string,queries:[2-3 neutral search queries]}],skipped_opinions:[string]}. "
        "Do not verify claims. Limit claims to " + str(max_claims) + ". INPUT:\n" + text[:settings.max_input_chars]
    )
    try:
        data = await _json_completion(prompt)
        claims = data.get("claims", [])
        if not isinstance(claims, list): raise ValueError("claims is not an array")
        cleaned = [{"claim":str(x["claim"])[:500], "queries":[str(q)[:240] for q in x.get("queries", [])[:3]]} for x in claims[:max_claims] if isinstance(x, dict) and x.get("claim")]
        return cleaned, [str(x)[:500] for x in data.get("skipped_opinions", [])]
    except Exception as exc:
        warnings.append(f"LLM claim extraction failed; deterministic fallback used ({type(exc).__name__}).")
        return mock_claims(text, max_claims)


async def verify_with_llm(claim: str, evidence: list[dict]) -> dict:
    if not _provider():
        ids = [item["id"] for item in evidence]
        cited = ", ".join(ids)
        reasoning = f"Retrieved sources {cited} do not provide a sufficiently clear stance." if ids else "No usable evidence was retrieved."
        return {"verdict":"Unverified", "confidence":20 if ids else 5, "reasoning":reasoning, "stances":[{"id":sid,"stance":"neutral"} for sid in ids]}
    prompt = (
        "Assess the claim using ONLY the evidence below. "
        "Return JSON with: verdict (Supported|Likely True|Mixed|Unverified|Likely False|Refuted), "
        "confidence integer 0-100, reasoning string, and stances array [{id,stance}] where stance is supports|refutes|neutral. "
        "Check EVERY part of the claim: if one part is true/supported and another part is false, exaggerated, missing key context, or contradicted (e.g., 'diuretic so it dehydrates you'), choose 'Mixed' — do NOT pick 'Supported' or 'Refuted'. "
        "Remember: when a fact_check entry evaluates a debunking headline, read its actual text before deciding stance. "
        "For 'Unverified', set confidence low (5-30), never 80-100. "
        "Cite ONLY supplied S IDs in reasoning. Never infer truth from absent evidence; prefer Unverified.\n"
        "CLAIM: " + claim + "\nEVIDENCE: " + json.dumps([{k:e.get(k) for k in ("id","title","url","source_tier","snippet","fact_check")} for e in evidence], ensure_ascii=False)
    )
    return await _json_completion(prompt)


async def investigate_with_llm(claim: str, evidence: list[dict], previous_summary: str | None = None) -> dict:
    if not _provider():
        ids = [item["id"] for item in evidence]
        cited = ", ".join(ids[:3])
        summary = (
            f"We looked a bit closer and found {len(ids)} source(s) ({cited}), but no AI key is turned on right now to read them for you."
            if ids else "We looked a bit closer, but could not find enough clear proof either way."
        )
        return {
            "simple_verdict": "Still Unclear",
            "headline": "Still unclear — take a quick look at the links below.",
            "summary": summary,
            "stances": [{"id": sid, "stance": "neutral"} for sid in ids],
        }
    context = f"\nPREVIOUS NOTE: {previous_summary[:600]}" if previous_summary else ""
    prompt = (
        "Do a quick, friendly deeper check for a non-technical reader using ONLY the evidence below. "
        "Return JSON with keys: "
        "simple_verdict (one of: 'Mostly True', 'Mostly False', 'Partly True', 'Still Unclear'), "
        "headline (one short friendly sentence in plain English, no jargon), "
        "summary (2 short plain-English sentences clarifying what is true, false, or missing; cite ONLY supplied S IDs like S1), "
        "and stances array [{id, stance}] where stance is supports|refutes|neutral. "
        "If evidence is still missing or genuinely split, choose 'Partly True' or 'Still Unclear' — never guess.\n"
        f"CLAIM: {claim}{context}\n"
        "EVIDENCE: " + json.dumps(
            [{k: e.get(k) for k in ("id", "title", "url", "source_tier", "snippet", "fact_check")} for e in evidence],
            ensure_ascii=False,
        )
    )
    return await _json_completion(prompt)


def classify_stance(claim: str, passage: str) -> str:
    return "neutral"
