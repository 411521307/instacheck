"""Scam, phishing-link, and fake-vs-real account detector (v11).

Combines safe, instant deterministic heuristics (never visits suspicious URLs!)
with live web search cross-checks and grounded LLM synthesis.
"""
from __future__ import annotations

import asyncio
import difflib
import json
import re
import unicodedata
from datetime import datetime, timezone
from urllib.parse import urlparse
from uuid import uuid4

from app.pipeline.llm_client import _json_completion, _provider
from app.pipeline.ml_judge import compute_agreement, predict_scam_ml
from app.pipeline.ranker import rank_and_label
from app.pipeline.search import search_claim
from app.pipeline.verify import _source, validate_citations

ALLOWED_RISK = {"Low Risk", "Suspicious", "High Risk"}
ALLOWED_STANCES = {"supports", "refutes", "neutral"}

SUSPICIOUS_TLDS = {
    ".xyz", ".top", ".click", ".tk", ".ml", ".ga", ".cf", ".gq", ".zip",
    ".shop", ".buzz", ".cfd", ".sbs", ".icu", ".monster", ".quest", ".rest",
}
SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "rb.gy", "is.gd", "shorturl.at", "cutt.ly", "ow.ly"}
FREE_EMAIL_DOMAINS = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "proton.me", "protonmail.com", "icloud.com"}

IMPERSONATION_WORDS = (
    "support", "helpdesk", "help", "official", "verify", "verification", "secure", "security",
    "service", "care", "admin", "cs", "team", "recovery", "refund", "claim", "promo", "giveaway",
    "prize", "winner", "bonus", "airdrop", "backup", "alt", "real", "vip", "login", "alert", "update",
)
MAJOR_BRANDS = (
    "paypal", "amazon", "apple", "google", "microsoft", "meta", "facebook", "instagram", "whatsapp",
    "telegram", "netflix", "binance", "coinbase", "chase", "wellsfargo", "citibank", "hsbc",
    "maybank", "cimb", "rhb", "tng", "touchngo", "shopee", "lazada", "grab", "dhl", "fedex", "usps", "irs", "lhdn",
)

MESSAGE_RULES: list[tuple[str, str, str, int, tuple[str, ...]]] = [
    (
        "high",
        "Asks for secret codes or passwords",
        "Legitimate banks, apps, and support teams never ask for your OTP, TAC, password, CVV, or crypto seed phrase.",
        35,
        ("otp", "tac", "verification code", "one-time password", "seed phrase", "recovery phrase", "private key", "cvv", "pin number", "share your password", "send the code"),
    ),
    (
        "high",
        "Unusual or irreversible payment request",
        "Scammers push gift cards, crypto, wire transfers, or 'processing fees' because they are hard to trace or reverse.",
        32,
        ("gift card", "apple card", "steam card", "usdt", "bitcoin", "crypto transfer", "wire transfer", "western union", "processing fee", "unlock fee", "release fee", "tax fee", "advance fee", "double your money", "guaranteed return", "guaranteed profit", "send money first"),
    ),
    (
        "medium",
        "Strong urgency or threat language",
        "Pressure tactics like '24 hours', 'suspended', or 'final warning' try to stop you from pausing to check.",
        22,
        ("account suspended", "will be suspended", "account frozen", "locked permanently", "24 hours", "within 24", "act now", "act immediately", "final warning", "urgent action", "verify immediately", "legal action", "arrest warrant", "warrant for your arrest"),
    ),
    (
        "medium",
        "Moves conversation off-platform",
        "Asking you to switch to Telegram, WhatsApp, or a private chat is a classic scammer tactic to dodge safety filters.",
        18,
        ("message me on whatsapp", "text me on whatsapp", "contact whatsapp", "move to telegram", "message me on telegram", "join our telegram", "dm me on telegram", "t.me/", "wa.me/", "add my whatsapp", "private telegram"),
    ),
    (
        "high",
        "Prize, lottery, or giveaway bait",
        "Unexpected wins, lucky draws, or 'free money' offers that require a reply, click, or fee are almost always scams.",
        28,
        ("you have won", "you won", "lucky winner", "congratulations winner", "claim your prize", "free giveaway", "unclaimed inheritance", "lottery winner", "selected to receive"),
    ),
    (
        "high",
        "Easy-money or fake task-job offer",
        "Offers paying large daily amounts for simple tasks (like/subscribe/reviewing items) are a common task-scam pattern.",
        28,
        ("like and subscribe", "earn $", "per day working from home", "daily income", "part-time task", "commission task", "no experience needed", "easy money", "passive income guaranteed", "double your investment", "investment mentor", "signals group"),
    ),
    (
        "medium",
        "Generic account-verification link prompt",
        "Messages telling you to click a link right now to 'verify' or 'restore' your account are a classic phishing hook.",
        20,
        ("click here to verify", "click the link below", "verify your account", "restore your account", "confirm your identity", "update your billing", "unusual login attempt", "kyc verification"),
    ),
]

HOMOGLYPH_MAP = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i",
    "А": "A", "Е": "E", "О": "O", "Р": "P", "С": "C", "Х": "X", "У": "Y", "І": "I",
    "0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "@": "a", "$": "s",
})


def _has_non_ascii_lookalike(text: str) -> bool:
    for ch in text:
        if ord(ch) > 127:
            name = unicodedata.name(ch, "")
            if any(tag in name for tag in ("CYRILLIC", "GREEK", "ZERO WIDTH", "MATHEMATICAL")):
                return True
    return False


def _normalize_handle(raw: str) -> str:
    text = raw.strip()
    if re.match(r"^https?://", text, re.I):
        parsed = urlparse(text)
        path = parsed.path.strip("/").split("/")[0] if parsed.path.strip("/") else ""
        text = path or (parsed.hostname or text)
    text = text.lstrip("@").strip().lower()
    return text


def _skeleton(raw: str) -> str:
    s = _normalize_handle(raw)
    s = s.translate(HOMOGLYPH_MAP)
    s = s.replace("rn", "m").replace("vv", "w")
    return re.sub(r"[^a-z0-9]", "", s)


def _detect_mode(content: str, requested_mode: str, official_reference: str | None) -> str:
    if requested_mode != "auto":
        return requested_mode
    stripped = content.strip()
    if re.match(r"^https?://\S+$", stripped, re.I):
        host = (urlparse(stripped).hostname or "").lower()
        if any(s in host for s in ("instagram.com", "tiktok.com", "facebook.com", "x.com", "twitter.com", "telegram.me", "t.me", "linkedin.com", "youtube.com")):
            return "account"
        return "url"
    if len(stripped.split()) <= 3 and ("@" in stripped or official_reference or re.match(r"^[a-zA-Z0-9._-]{3,40}$", stripped)):
        return "account"
    if re.search(r"https?://\S+", stripped, re.I) and len(stripped) < 120 and len(stripped.split()) <= 6:
        return "url"
    return "message"


def _analyze_account(content: str, official_ref: str | None) -> tuple[list[dict], dict | None, int, str]:
    flags: list[dict] = []
    score = 0
    suspect_clean = _normalize_handle(content)
    suspect_skel = _skeleton(content)
    scam_type = "Unclear Account"

    if _has_non_ascii_lookalike(content):
        flags.append({
            "severity": "high",
            "label": "Hidden lookalike characters detected",
            "detail": "This handle contains non-standard Cyrillic/Greek/invisible characters designed to mimic real letters.",
        })
        score += 45
        scam_type = "Fake Account / Impersonation"

    digits = sum(ch.isdigit() for ch in suspect_clean)
    seps = suspect_clean.count("_") + suspect_clean.count(".") + suspect_clean.count("-")
    if digits >= 3:
        flags.append({
            "severity": "medium",
            "label": "Extra numbers in handle",
            "detail": f"'{suspect_clean}' has {digits} digits — scammers often add numbers when the real handle is taken.",
        })
        score += 18
    if seps >= 2:
        flags.append({
            "severity": "medium",
            "label": "Multiple underscores, dots, or dashes",
            "detail": "Extra punctuation is commonly used to create lookalike copycat handles.",
        })
        score += 14

    matched_words = [w for w in IMPERSONATION_WORDS if w in re.split(r"[^a-z0-9]+", suspect_clean) or (len(w) >= 5 and w in suspect_clean)]
    if matched_words:
        uniq = list(dict.fromkeys(matched_words))[:4]
        flags.append({
            "severity": "high" if any(w in {"support", "helpdesk", "giveaway", "prize", "refund", "verify", "admin", "backup", "claim", "airdrop"} for w in uniq) else "medium",
            "label": f"Impersonation wording ({', '.join(uniq)})",
            "detail": "Fake accounts often add words like 'support', 'official', 'verify', or 'giveaway' next to a brand name.",
        })
        score += 28 if any(w in {"support", "helpdesk", "giveaway", "prize", "refund", "verify", "admin"} for w in uniq) else 15
        scam_type = "Fake Account / Impersonation"

    compare = None
    target_official = official_ref.strip() if official_ref and official_ref.strip() else None
    if target_official:
        off_clean = _normalize_handle(target_official)
        off_skel = _skeleton(target_official)
        if suspect_clean == off_clean and not _has_non_ascii_lookalike(content):
            compare = {
                "suspect": content.strip(),
                "official": target_official,
                "similarity_percent": 100,
                "verdict": "Exact handle match (still verify the verified badge and profile history on the platform).",
            }
            scam_type = "Likely Legitimate"
        else:
            sim_raw = difflib.SequenceMatcher(None, suspect_clean, off_clean).ratio()
            sim_skel = difflib.SequenceMatcher(None, suspect_skel, off_skel).ratio()
            best_sim = round(max(sim_raw, sim_skel) * 100)
            contains_brand = bool(off_skel and len(off_skel) >= 3 and off_skel in suspect_skel)
            if sim_skel > sim_raw + 0.08 or (best_sim >= 70 and suspect_clean != off_clean):
                flags.append({
                    "severity": "high",
                    "label": "Lookalike / typosquatting of the real account",
                    "detail": f"'{suspect_clean}' is {best_sim}% similar to '{off_clean}' using swapped characters or small edits.",
                })
                score += 42
                scam_type = "Fake Account / Impersonation"
                comp_verdict = "Likely impersonating the real account — handles look nearly identical but do NOT match."
            elif contains_brand and suspect_clean != off_clean:
                flags.append({
                    "severity": "high",
                    "label": "Adds extra words/numbers onto the real brand name",
                    "detail": f"Contains '{off_clean}' inside '{suspect_clean}', a classic fake-support or clone-account trick.",
                })
                score += 36
                scam_type = "Fake Account / Impersonation"
                comp_verdict = "Suspicious copycat — uses the real brand name with extra text added."
            else:
                comp_verdict = "Handles do not match. Double-check the real account on the brand's official website."
                score += 10
            compare = {
                "suspect": content.strip(),
                "official": target_official,
                "similarity_percent": best_sim,
                "verdict": comp_verdict,
            }
    else:
        for brand in MAJOR_BRANDS:
            if brand in suspect_skel and suspect_skel != brand:
                flags.append({
                    "severity": "medium",
                    "label": f"Contains well-known brand name '{brand}'",
                    "detail": "Make sure this is truly the official account linked from the company's real website.",
                })
                score += 20
                if scam_type == "Unclear Account":
                    scam_type = "Possible Impersonation"
                break

    if re.search(r"([a-z0-9])\1{2,}", suspect_skel):
        flags.append({
            "severity": "low",
            "label": "Repeated characters",
            "detail": "Triple repeated letters/digits can be used to spoof an already-taken username.",
        })
        score += 10

    return flags, compare, min(score, 100), scam_type


def _analyze_url(url_text: str, official_ref: str | None) -> tuple[list[dict], dict | None, int, str]:
    flags: list[dict] = []
    score = 0
    scam_type = "Suspicious Link"
    first_url = re.search(r"https?://\S+", url_text, re.I)
    raw = first_url.group(0) if first_url else url_text.strip()
    if not re.match(r"^https?://", raw, re.I):
        raw = "https://" + raw
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()
    host_skel = _skeleton(host)

    if parsed.scheme == "http":
        flags.append({
            "severity": "medium",
            "label": "Not encrypted (uses http:// instead of https://)",
            "detail": "Real banks, shops, and login pages use https:// to protect your data.",
        })
        score += 22
    if "@" in (parsed.netloc or ""):
        flags.append({
            "severity": "high",
            "label": "Deceptive '@' trick in link",
            "detail": "Everything before '@' is ignored by browsers — this hides the real website destination.",
        })
        score += 48
        scam_type = "Phishing Link"
    if host.startswith("xn--") or ".xn--" in host or _has_non_ascii_lookalike(host):
        flags.append({
            "severity": "high",
            "label": "Lookalike / punycode web address",
            "detail": "Special characters are disguised to make a fake domain look like a real brand.",
        })
        score += 45
        scam_type = "Phishing Link"
    if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host):
        flags.append({
            "severity": "high",
            "label": "Uses a raw IP address instead of a domain name",
            "detail": "Legitimate services almost never send users to a bare number address.",
        })
        score += 42
        scam_type = "Phishing Link"
    if any(host == t or host.endswith(t) for t in SUSPICIOUS_TLDS):
        flags.append({
            "severity": "high",
            "label": "High-risk cheap domain ending",
            "detail": f"'{host}' uses a domain ending commonly abused by disposable scam/phishing sites.",
        })
        score += 32
        scam_type = "Phishing Link"
    if host in SHORTENERS:
        flags.append({
            "severity": "medium",
            "label": "Shortened link hides destination",
            "detail": f"'{host}' conceals the real site — be extra cautious before opening.",
        })
        score += 20
    if host.count(".") >= 3:
        flags.append({
            "severity": "medium",
            "label": "Many subdomains stacked together",
            "detail": f"'{host}' may put a real brand name early while the real site is at the very end.",
        })
        score += 22

    word_hits = [w for w in ("login", "signin", "verify", "secure", "account", "update", "wallet", "claim", "refund", "kyc", "unlock") if w in raw.lower()]
    if word_hits:
        flags.append({
            "severity": "medium",
            "label": f"Login/urgency keywords in link ({', '.join(word_hits[:3])})",
            "detail": "Phishing URLs commonly include words like 'login', 'verify', or 'secure' to seem official.",
        })
        score += 22
        scam_type = "Phishing Link"

    compare = None
    check_brands = [official_ref.strip()] if official_ref and official_ref.strip() else list(MAJOR_BRANDS)
    for b in check_brands:
        b_skel = _skeleton(b)
        if not b_skel or len(b_skel) < 3:
            continue
        root_domain = ".".join(host.split(".")[-2:])
        if b_skel in host_skel and not root_domain.startswith(b_skel + "."):
            flags.append({
                "severity": "high",
                "label": f"Uses '{b}' inside a different domain",
                "detail": f"The real owner of '{host}' is '{root_domain}', not '{b}'.",
            })
            score += 40
            scam_type = "Phishing Link"
            if official_ref:
                compare = {
                    "suspect": host,
                    "official": official_ref.strip(),
                    "similarity_percent": round(difflib.SequenceMatcher(None, host_skel, b_skel).ratio() * 100),
                    "verdict": f"Domain '{root_domain}' does not appear to be the official site for '{official_ref.strip()}'.",
                }
            break

    return flags, compare, min(score, 100), scam_type


def _analyze_message(content: str, official_ref: str | None) -> tuple[list[dict], dict | None, int, str]:
    flags: list[dict] = []
    score = 0
    lower = content.lower()
    scam_type = "Likely Legitimate"
    top_weight = 0

    for severity, label, detail, weight, phrases in MESSAGE_RULES:
        hits = [p for p in phrases if p in lower]
        if hits:
            flags.append({"severity": severity, "label": label, "detail": f"{detail} (Matched: {', '.join(hits[:2])})"})
            score += weight
            if weight > top_weight:
                top_weight = weight
                if "secret codes" in label:
                    scam_type = "OTP / Account Takeover"
                elif "payment" in label:
                    scam_type = "Advance-Fee / Payment Scam"
                elif "Prize" in label:
                    scam_type = "Prize / Giveaway Scam"
                elif "Easy-money" in label:
                    scam_type = "Job / Task Scam"
                elif "verification link" in label:
                    scam_type = "Phishing Message"
                elif "urgency" in label:
                    scam_type = "Urgent Scam / Impersonation"
                else:
                    scam_type = "Suspicious Message"

    urls = re.findall(r"https?://\S+", content, re.I)
    for u in urls[:2]:
        u_flags, _, u_score, u_type = _analyze_url(u, official_ref)
        for uf in u_flags:
            if uf["label"] not in {f["label"] for f in flags}:
                flags.append(uf)
        score = min(100, score + round(u_score * 0.6))
        if u_score >= 40:
            scam_type = u_type

    email_match = re.search(r"[\w.+-]+@([\w.-]+\.[a-z]{2,})", lower)
    if email_match and email_match.group(1) in FREE_EMAIL_DOMAINS:
        if any(b in lower for b in ("bank", "paypal", "amazon", "official", "support", "irs", "police", "customs", "dhl", "fedex", "lhdn")):
            flags.append({
                "severity": "high",
                "label": "Free email pretending to be an official organization",
                "detail": f"Uses '@{email_match.group(1)}' even though the message claims to be a company/bank/agency.",
            })
            score += 34
            scam_type = "Impersonation Scam"

    compare = None
    if official_ref and official_ref.strip() and not urls:
        compare = {
            "suspect": content.strip()[:80],
            "official": official_ref.strip(),
            "similarity_percent": 0,
            "verdict": "Always confirm directly through the real company's official app or website — never from the message itself.",
        }

    return flags, compare, min(score, 100), scam_type if flags else "No Obvious Scam Signals"


def _default_steps(risk_level: str, mode: str) -> list[str]:
    if risk_level == "High Risk":
        return [
            "Do NOT click any links, send money, or share OTP/passwords.",
            "Block and report the account, link, or sender on the platform.",
            "Verify directly using the official app or website typed in by yourself.",
        ]
    if risk_level == "Suspicious":
        return [
            "Pause before replying, clicking, or sharing any personal info.",
            "Check the real brand's official website to confirm their genuine handle or contact info.",
            "Ask someone you trust if anything feels rushed or too good to be true.",
        ]
    if mode == "account":
        return [
            "Still check the account's followers, join date, and verification badge before trusting it.",
            "Never share passwords or one-time codes even with accounts that look real.",
        ]
    return [
        "No major red flags showed up, but stay careful if anyone later asks for money or secret codes.",
    ]


def _risk_from_score(score: int) -> str:
    if score >= 55:
        return "High Risk"
    if score >= 25:
        return "Suspicious"
    return "Low Risk"


def _build_queries(content: str, mode: str, official_ref: str | None) -> list[str]:
    target = _normalize_handle(content) if mode == "account" else (urlparse(content if "://" in content else "https://" + content).hostname or content[:80]) if mode == "url" else " ".join(content.split())[:100]
    queries = [f"{target} scam fake"]
    if official_ref and official_ref.strip():
        queries.append(f"{official_ref.strip()} official website account")
    return queries[:2]


def decide_smart_route(content: str, official_reference: str | None = None) -> tuple[str, str]:
    """Classify ANY pasted text/link/handle into ('scam', mode) or ('fact', 'url'|'text')."""
    text = content.strip()
    has_ref = bool(official_reference and official_reference.strip())
    if has_ref:
        mode = _detect_mode(text, "auto", official_reference)
        return ("scam", mode)

    if re.match(r"^https?://\S+$", text, re.I):
        host = (urlparse(text).hostname or "").lower()
        if any(s in host for s in ("instagram.com", "tiktok.com", "facebook.com", "x.com", "twitter.com", "telegram.me", "t.me", "linkedin.com")):
            return ("scam", "account")
        flags, _, score, _ = _analyze_url(text, None)
        if score >= 20 or any(f["severity"] == "high" for f in flags):
            return ("scam", "url")
        return ("fact", "url")

    # Bare @handle or short username-like token
    if len(text.split()) == 1 and (text.startswith("@") or (_has_non_ascii_lookalike(text) and len(text) <= 45)):
        return ("scam", "account")

    # Check message for unmistakable scam signals (OTP, phishing links, urgency+money, prize, task scam, etc.)
    flags, _, score, _ = _analyze_message(text, None)
    if score >= 25 or any(f["severity"] == "high" for f in flags):
        return ("scam", "message")

    return ("fact", "text")


async def analyze_scam(content: str, official_reference: str | None = None, mode: str = "auto") -> dict:
    import time
    started = time.perf_counter()
    warnings: list[str] = []
    detected_mode = _detect_mode(content, mode, official_reference)

    if detected_mode == "account":
        flags, compare, base_score, scam_type = _analyze_account(content, official_reference)
    elif detected_mode == "url":
        flags, compare, base_score, scam_type = _analyze_url(content, official_reference)
    else:
        flags, compare, base_score, scam_type = _analyze_message(content, official_reference)

    queries = _build_queries(content, detected_mode, official_reference)
    groups = await asyncio.gather(*(search_claim(q, warnings) for q in queries))
    found = [item for group in groups for item in group]
    evidence = rank_and_label(found, limit=4, max_per_domain=1)

    # Judge 1: Offline Local ML Model (trained on UCI SMS Spam Collection — <5ms, zero API)
    ml_judge = predict_scam_ml(content) if detected_mode == "message" else None
    if ml_judge and ml_judge["scam_probability"] >= 0.70 and base_score < 55:
        ml_pct = round(ml_judge["scam_probability"] * 100)
        flags.append({
            "severity": "high",
            "label": f"Offline AI model flagged spam/scam pattern ({ml_pct}%)",
            "detail": f"{ml_judge['model']} trained on {ml_judge['dataset']} detected strong wording similarity to real scam/spam messages.",
        })
        base_score = max(base_score, min(90, round(ml_pct * 0.85)))
        if scam_type == "No Obvious Scam Signals":
            scam_type = "Likely Spam / Scam Message"
    elif ml_judge and ml_judge["scam_probability"] >= 0.45 and base_score < 25:
        ml_pct = round(ml_judge["scam_probability"] * 100)
        flags.append({
            "severity": "medium",
            "label": f"Offline AI model noticed possible spam pattern ({ml_pct}%)",
            "detail": "Wording partially resembles known spam/scam messages — pause before replying.",
        })
        base_score = max(base_score, 32)

    risk_level = _risk_from_score(base_score)
    risk_score = base_score
    headline = (
        f"High scam risk — looks like {scam_type.lower()}." if risk_level == "High Risk"
        else f"Be careful — some warning signs spotted ({scam_type.lower()})." if risk_level == "Suspicious"
        else "No major scam signs found in this quick check."
    )
    summary = (
        f"We found {len(flags)} warning sign(s) including: {', '.join(f['label'] for f in flags[:2])}."
        if flags else "We didn't spot common scam patterns, impersonation tricks, or risky link formatting — still verify independently before sharing money or codes."
    )
    safe_steps = _default_steps(risk_level, detected_mode)
    sources = [_source(item, "neutral") for item in evidence]

    if _provider():
        evidence_ids = {item["id"] for item in evidence}
        prompt = (
            "You are a friendly scam & fake-account checker helping a beginner stay safe. "
            "Assess the INPUT using the deterministic RED_FLAGS plus the live web EVIDENCE (never claim you logged into private social media). "
            "Note: we intentionally do NOT fetch suspicious URLs for safety. "
            "Return JSON with keys: "
            "risk_level ('Low Risk'|'Suspicious'|'High Risk'), "
            "risk_score (integer 0-100), "
            "scam_type (short plain-English label), "
            "headline (1 short plain-English sentence), "
            "summary (2 short plain-English sentences; if citing evidence, ONLY cite supplied S IDs like S1), "
            "safe_next_steps (array of 2-3 short actionable tips), "
            "and stances (array of {id, stance} where stance is supports|refutes|neutral relative to it being a scam/fake). "
            "Keep risk_score at least as cautious as RED_FLAGS suggest when strong spoofing/OTP/phishing signals exist.\n"
            f"MODE: {detected_mode}\n"
            f"INPUT: {content[:1500]}\n"
            f"OFFICIAL_REFERENCE: {official_reference or 'none'}\n"
            f"ACCOUNT_COMPARE: {json.dumps(compare, ensure_ascii=False)}\n"
            f"RED_FLAGS (base_score={base_score}): {json.dumps(flags, ensure_ascii=False)}\n"
            "EVIDENCE: " + json.dumps([{k: e.get(k) for k in ("id", "title", "url", "source_tier", "snippet")} for e in evidence], ensure_ascii=False)
        )
        try:
            data = await _json_completion(prompt)
            cand_level = data.get("risk_level", risk_level)
            cand_score = int(data.get("risk_score", risk_score))
            cand_summary = str(data.get("summary", summary)).strip()[:800]
            if cand_level not in ALLOWED_RISK or not 0 <= cand_score <= 100:
                raise ValueError("invalid risk fields")
            validate_citations(cand_summary, evidence_ids)
            stance_map = {}
            for s in data.get("stances", []):
                sid, st = s.get("id"), s.get("stance")
                if sid not in evidence_ids or st not in ALLOWED_STANCES:
                    raise ValueError("invalid stance")
                stance_map[sid] = st
            risk_level = cand_level
            risk_score = max(cand_score, base_score) if base_score >= 55 else cand_score
            if risk_score >= 55:
                risk_level = "High Risk"
            scam_type = str(data.get("scam_type", scam_type)).strip()[:80] or scam_type
            headline = str(data.get("headline", headline)).strip()[:240] or headline
            summary = cand_summary or summary
            steps = data.get("safe_next_steps")
            if isinstance(steps, list) and steps:
                safe_steps = [str(x)[:200] for x in steps[:3] if x]
            sources = [_source(item, stance_map.get(item["id"], "neutral")) for item in evidence]
        except Exception as exc:
            warnings.append(f"Used built-in scam rules because AI review was unavailable ({type(exc).__name__}).")

    if ml_judge is not None:
        ml_judge["agreement"] = compute_agreement(ml_judge["label"], risk_level)

    return {
        "id": str(uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "detected_mode": detected_mode,
        "risk_level": risk_level,
        "risk_score": risk_score,
        "scam_type": scam_type,
        "headline": headline,
        "summary": summary,
        "compare": compare,
        "ml_judge": ml_judge,
        "red_flags": flags,
        "safe_next_steps": safe_steps,
        "sources": sources,
        "processing_ms": round((time.perf_counter() - started) * 1000),
        "warnings": list(dict.fromkeys(warnings)),
    }
