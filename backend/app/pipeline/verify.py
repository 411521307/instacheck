import re
from urllib.parse import urlparse

from app.pipeline.llm_client import investigate_with_llm, verify_with_llm

ALLOWED_VERDICTS = {"Supported", "Likely True", "Mixed", "Unverified", "Likely False", "Refuted"}
ALLOWED_STANCES = {"supports", "refutes", "neutral"}
ALLOWED_SIMPLE_VERDICTS = {"Mostly True", "Mostly False", "Partly True", "Still Unclear"}


def validate_citations(text: str, evidence_ids: set[str]) -> str:
    ids = re.findall(r"\bS\d+\b", text)
    unknown = set(ids) - evidence_ids
    if unknown: raise ValueError(f"Unknown evidence ID(s): {', '.join(sorted(unknown))}")
    return text


def _source(item: dict, stance: str = "neutral") -> dict:
    url = item["url"]
    return {"id":item["id"], "title":item.get("title", "Untitled"), "url":url, "domain":urlparse(url).hostname or "", "source_tier":item.get("source_tier", "unknown"), "stance":stance, "snippet":item.get("snippet", ""), "published_date":None}


def _fact_check(item: dict) -> dict | None:
    record = item.get("fact_check")
    if not isinstance(record, dict): return None
    publisher = record.get("publisher")
    publisher_name = publisher.get("name") if isinstance(publisher, dict) else None
    title = record.get("title") or item.get("title") or "Fact check"
    rating = record.get("textualRating")
    url = item.get("url")
    parsed = urlparse(url) if isinstance(url, str) else None
    if not parsed or parsed.scheme not in {"http", "https"} or not parsed.hostname: return None
    return {"publisher":publisher_name if isinstance(publisher_name, str) and publisher_name else "Unknown publisher", "title":title if isinstance(title, str) else "Fact check", "rating":rating if isinstance(rating, str) else "", "url":url}


async def verify_claim(claim: str, evidence: list[dict], warnings: list[str] | None = None) -> dict:
    warnings = warnings if warnings is not None else []
    evidence_ids = {item["id"] for item in evidence}
    try:
        data = await verify_with_llm(claim, evidence) if evidence else {"verdict":"Unverified","confidence":5,"reasoning":"No usable evidence was retrieved.","stances":[]}
        verdict = data.get("verdict", "Unverified")
        if verdict not in ALLOWED_VERDICTS: raise ValueError("invalid verdict")
        confidence = int(data.get("confidence", 5))
        if not 0 <= confidence <= 100: raise ValueError("invalid confidence")
        if verdict == "Unverified":
            confidence = min(confidence, 35)
        reasoning = str(data.get("reasoning", ""))
        validate_citations(reasoning, evidence_ids)
        stance_map = {}
        for item in data.get("stances", []):
            sid, stance = item.get("id"), item.get("stance")
            if sid not in evidence_ids: raise ValueError(f"Unknown evidence ID: {sid}")
            if stance not in ALLOWED_STANCES: raise ValueError("invalid stance")
            stance_map[sid] = stance
        sources = [_source(item, stance_map.get(item["id"], "neutral")) for item in evidence]
        fact_checks = [value for item in evidence if (value := _fact_check(item))]
        return {"claim":claim, "verdict":verdict, "confidence":confidence, "reasoning":reasoning or "No evidence-grounded reasoning was returned.", "fact_checks":fact_checks, "sources":sources}
    except Exception as exc:
        warnings.append(f"Verification response rejected; claim left Unverified ({type(exc).__name__}).")
        return {"claim":claim, "verdict":"Unverified", "confidence":5, "reasoning":"The verifier response was invalid or could not be checked against retrieved evidence.", "fact_checks":[], "sources":[_source(item) for item in evidence]}


async def investigate_claim(claim: str, evidence: list[dict], previous_summary: str | None = None, warnings: list[str] | None = None) -> dict:
    warnings = warnings if warnings is not None else []
    evidence_ids = {item["id"] for item in evidence}
    if not evidence:
        return {
            "claim": claim,
            "simple_verdict": "Still Unclear",
            "headline": "Still unclear — we couldn't find clear proof online.",
            "summary": "A quick second search didn't turn up reliable sources that clearly confirm or disprove this claim.",
            "sources": [],
        }
    try:
        data = await investigate_with_llm(claim, evidence, previous_summary)
        simple_verdict = data.get("simple_verdict", "Still Unclear")
        if simple_verdict not in ALLOWED_SIMPLE_VERDICTS:
            raise ValueError("invalid simple_verdict")
        headline = str(data.get("headline", "")).strip()[:240]
        summary = str(data.get("summary", "")).strip()[:800]
        validate_citations(summary, evidence_ids)
        stance_map = {}
        for item in data.get("stances", []):
            sid, stance = item.get("id"), item.get("stance")
            if sid not in evidence_ids:
                raise ValueError(f"Unknown evidence ID: {sid}")
            if stance not in ALLOWED_STANCES:
                raise ValueError("invalid stance")
            stance_map[sid] = stance
        sources = [_source(item, stance_map.get(item["id"], "neutral")) for item in evidence]
        return {
            "claim": claim,
            "simple_verdict": simple_verdict,
            "headline": headline or "Here is what a closer look found.",
            "summary": summary or "Check the linked sources below for the clearest picture.",
            "sources": sources,
        }
    except Exception as exc:
        warnings.append(f"Deeper investigation fell back to Still Unclear ({type(exc).__name__}).")
        return {
            "claim": claim,
            "simple_verdict": "Still Unclear",
            "headline": "Still unclear — here are the closest sources we found.",
            "summary": "We couldn't get a clear final answer automatically, so check the links below directly.",
            "sources": [_source(item) for item in evidence],
        }
