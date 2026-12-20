from urllib.parse import urlparse

HIGH = {"reuters.com", "apnews.com", "bbc.com", "snopes.com", "factcheck.org", "politifact.com"}
LOW = {"theonion.com", "babylonbee.com", "reddit.com", "x.com", "twitter.com", "facebook.com", "tiktok.com"}


def _matches(host: str, domains: set[str]) -> bool:
    return any(host == domain or host.endswith("." + domain) for domain in domains)


def source_tier(url: str) -> str:
    host = (urlparse(url).hostname or "").lower().removeprefix("www.")
    if _matches(host, LOW): return "low"
    if host.endswith((".gov", ".edu")) or _matches(host, HIGH): return "high"
    if _matches(host, {"wikipedia.org", "britannica.com", "who.int", "un.org"}) or host.endswith(".org"): return "medium"
    return "unknown"


def rank_and_label(items: list[dict], start: int = 1, limit: int = 5, max_per_domain: int = 2) -> list[dict]:
    seen, out, groups = set(), [], {}
    for item in items:
        url = item.get("url") or item.get("href")
        if not url or url in seen: continue
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname: continue
        seen.add(url)
        normalized = {**item, "url": url}
        groups.setdefault(item.get("provider", "other"), []).append(normalized)
    priority = {"high":0, "medium":1, "unknown":2, "low":3}
    for provider, group in groups.items():
        groups[provider] = sorted(group, key=lambda item: priority[source_tier(item["url"])])
    providers = list(groups)
    ordered = []
    domain_counts: dict[str, int] = {}
    deferred: list[dict] = []
    while providers and len(ordered) < limit:
        remaining = []
        for provider in providers:
            group = groups[provider]
            if group and len(ordered) < limit:
                candidate = group.pop(0)
                host = (urlparse(candidate["url"]).hostname or "").lower().removeprefix("www.")
                if max_per_domain and domain_counts.get(host, 0) >= max_per_domain:
                    deferred.append(candidate)
                else:
                    domain_counts[host] = domain_counts.get(host, 0) + 1
                    ordered.append(candidate)
            if group: remaining.append(provider)
        providers = remaining
    for candidate in deferred:
        if len(ordered) >= limit: break
        ordered.append(candidate)
    for item in ordered:
        url = item["url"]
        host = (urlparse(url).hostname or "").lower()
        entry = {**item, "id": f"S{start + len(out)}", "domain": host, "source_tier": source_tier(url), "snippet": item.get("body", "")[:1200]}
        if item.get("fact_check"): entry["fact_check"] = item["fact_check"]
        out.append(entry)
    return out
