"""Offline Local ML Judge (v13) — TF-IDF (word+char) + LogisticRegression.

Trained by ml/train_scam_model.py on the public UCI SMS Spam Collection (5,574 messages).
Loaded lazily once per process for <5ms offline inference with zero network calls.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

MODEL_PATH = Path(__file__).resolve().parent.parent / "ml" / "scam_model.joblib"
_BUNDLE: dict[str, Any] | None = None
_LOAD_FAILED = False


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
