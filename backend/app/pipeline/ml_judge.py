"""Offline Local ML Judge (v13) — TF-IDF (word+char) + LogisticRegression.

Trained by ml/train_scam_model.py on the public UCI SMS Spam Collection (5,574 messages).
Loaded lazily once per process for <5ms offline inference with zero network calls.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

MODEL_PATH = Path(__file__).resolve().parent.parent / "ml" / "scam_model.joblib"
NEWS_MODEL_PATH = Path(__file__).resolve().parent.parent / "ml" / "news_model.joblib"
_BUNDLE: dict[str, Any] | None = None
_LOAD_FAILED = False
_NEWS_BUNDLE: dict[str, Any] | None = None
_NEWS_LOAD_FAILED = False

NEWS_STYLE_RULES: list[tuple[str, str, str, int, tuple[str, ...]]] = [
    (
        "high",
        "Emotional urgency & panic triggers",
        "Phrases like 'BREAKING', 'emergency', or 'withdraw cash immediately' pressure you to react before verifying.",
        25,
        ("breaking:", "breaking ", "withdraw cash", "emergency grid", "blackout", "starting tonight", "act immediately", "before midnight", "stockpile", "martial law"),
    ),
    (
        "high",
        "Vague, unverifiable sources",
        "Relies on 'leaked memos' or 'anonymous insiders' without naming a verifiable official document or person.",
        25,
        ("leaked internal memo", "leaked memo", "anonymous insider", "unnamed insider", "secret memo", "unnamed source", "leaked document", "whistleblower claims"),
    ),
    (
        "high",
        "Conspiracy / suppression framing",
        "Claims the 'mainstream media is burying this' to explain why no real news outlet is reporting it.",
        25,
        ("mainstream media is burying", "media is hiding", "they don't want people", "they don't want you to know", "media won't report", "media is silent", "being suppressed", "buried by the media"),
    ),
    (
        "high",
        "Engagement / viral share bait",
        "Commands like 'SHARE THIS BEFORE IT GETS DELETED!!' try to spread panic before anyone fact-checks it.",
        25,
        ("share this before", "before it gets deleted", "before this is deleted", "repost before", "share before they delete", "pass this on before", "wake up people"),
    ),
]


def _load_bundle() -> dict[str, Any] | None:
    global _BUNDLE, _LOAD_FAILED
    if _BUNDLE is not None:
        return _BUNDLE
    if _LOAD_FAILED or not MODEL_PATH.exists():
        _LOAD_FAILED = True
        return None
    try:
        import joblib
        _BUNDLE = joblib.load(MODEL_PATH)
        return _BUNDLE
    except Exception:
        _LOAD_FAILED = True
        return None


def predict_scam_ml(text: str) -> dict[str, Any] | None:
    """Return offline ML verdict dict, or None if the model artifact is unavailable."""
    bundle = _load_bundle()
    if not bundle:
        return None
    pipe = bundle["pipeline"]
    clean = " ".join(str(text or "").split())
    if len(clean) < 8:
        return None
    prob = float(pipe.predict_proba([clean])[0][1]) if bundle.get("has_proba") else float(pipe.predict([clean])[0])
    prob = max(0.0, min(1.0, prob))
    label = "scam" if prob >= 0.50 else ("uncertain" if prob >= 0.30 else "safe")
    return {
        "model": bundle.get("model_name", "Local ML Scam Model"),
        "dataset": bundle.get("dataset", "UCI SMS Spam Collection"),
        "label": label,
        "scam_probability": round(prob, 3),
        "agreement": "n/a",
    }


def compute_agreement(ml_label: str, risk_level: str) -> str:
    """Compare Judge 1 (offline ML) against Judge 2 (rules + web + Gemini)."""
    j2_risky = risk_level in {"High Risk", "Suspicious"}
    if ml_label == "uncertain":
        return "mixed"
    if (ml_label == "scam" and j2_risky) or (ml_label == "safe" and not j2_risky):
        return "agree"
    return "disagree"


def _load_news_bundle() -> dict[str, Any] | None:
    global _NEWS_BUNDLE, _NEWS_LOAD_FAILED
    if _NEWS_BUNDLE is not None:
        return _NEWS_BUNDLE
    if _NEWS_LOAD_FAILED or not NEWS_MODEL_PATH.exists():
        _NEWS_LOAD_FAILED = True
        return None
    try:
        import joblib
        _NEWS_BUNDLE = joblib.load(NEWS_MODEL_PATH)
        return _NEWS_BUNDLE
    except Exception:
        _NEWS_LOAD_FAILED = True
        return None


def analyze_news_style(text: str) -> tuple[list[dict[str, str]], int]:
    """Detect viral panic, vague attribution, conspiracy framing, share bait, and pseudo-news domains."""
    lower = str(text or "").lower()
    flags: list[dict[str, str]] = []
    score = 0
    for severity, label, detail, weight, phrases in NEWS_STYLE_RULES:
        hits = [p.strip() for p in phrases if p in lower]
        if hits:
            flags.append({"severity": severity, "label": label, "detail": f"{detail} (Matched: {', '.join(hits[:2])})"})
            score += weight

    # Pseudo-news domain pattern (e.g. DailyTruthWire24.com, PatriotTruth24.net)
    domains = re.findall(r"\b([a-z0-9-]{4,}\.(?:com|net|org|info|co))\b", lower)
    for dom in domains:
        if any(w in dom for w in ("truth", "wire", "patriot", "insider", "exposed", "leaks", "freedom", "realnews")) and re.search(r"\d{2}", dom):
            flags.append({
                "severity": "medium",
                "label": "Suspicious pseudo-news website name",
                "detail": f"'{dom}' uses sensational buzzwords/numbers typical of unverified clickbait sites.",
            })
            score += 20
            break

    return flags, min(100, score)


def predict_news_judge(text: str, overall_verdict: str) -> dict[str, Any] | None:
    """Offline Judge 1 for fake/viral news articles & posts."""
    clean = " ".join(str(text or "").split())
    flags, style_score = analyze_news_style(clean)
    is_article_like = len(clean) >= 140 or len(re.findall(r"[.!?]\s+\S", clean)) >= 1
    if not flags and not is_article_like:
        return None

    bundle = _load_news_bundle()
    ml_prob = 0.0
    model_name = "Viral Fake-News Style Scanner"
    dataset_name = "Style heuristics"
    if bundle:
        pipe = bundle["pipeline"]
        ml_prob = float(pipe.predict_proba([clean[:6000]])[0][1])
        ml_prob = max(0.0, min(1.0, ml_prob))
        model_name = bundle.get("model_name", "Local ML Fake-News Model")
        dataset_name = bundle.get("dataset", "Fake/Real News Dataset")

    combined = min(1.0, max(ml_prob, style_score / 100.0)) if flags else ml_prob
    label = "fake" if combined >= 0.60 else ("uncertain" if combined >= 0.40 else "real")
    risk_level = "High Risk" if (style_score >= 50 or combined >= 0.72) else ("Suspicious" if combined >= 0.45 else "Low Risk")

    if label == "uncertain":
        agreement = "mixed"
    elif (label == "fake" and overall_verdict in {"Refuted", "Likely False", "Mixed", "Unverified"}) or (label == "real" and overall_verdict in {"Supported", "Likely True"}):
        agreement = "agree"
    else:
        agreement = "disagree"

    return {
        "model": model_name,
        "dataset": dataset_name,
        "label": label,
        "fake_probability": round(combined, 3),
        "risk_level": risk_level,
        "red_flags": flags,
        "agreement": agreement,
    }
