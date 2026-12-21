import asyncio

from fastapi.testclient import TestClient

from app.main import app
from app.pipeline import scam

client = TestClient(app)


def test_fake_vs_real_account_spoofing():
    flags, compare, score, scam_type = scam._analyze_account("@maybank_support_my2", "Maybank")
    assert score >= 55
    assert scam_type == "Fake Account / Impersonation"
    assert compare is not None
    assert compare["official"] == "Maybank"
    assert any("Impersonation" in f["label"] for f in flags)


def test_typosquat_and_homoglyph_detection():
    flags_t, compare_t, score_t, _ = scam._analyze_account("@paypa1", "@paypal")
    assert score_t >= 40
    assert compare_t and compare_t["similarity_percent"] >= 80
    assert any("Lookalike" in f["label"] for f in flags_t)

    flags_h, _, score_h, _ = scam._analyze_account("@pаypal", "paypal")  # Cyrillic 'а'
    assert score_h >= 45
    assert any("lookalike characters" in f["label"].lower() for f in flags_h)


def test_exact_matching_account_low_risk():
    flags, compare, score, scam_type = scam._analyze_account("@nasa", "@nasa")
    assert score == 0
    assert compare["similarity_percent"] == 100
    assert scam_type == "Likely Legitimate"
    assert flags == []


def test_phishing_url_detection_without_fetching():
    flags, _, score, scam_type = scam._analyze_url("http://paypal.com@verify-login.xyz/account", "paypal")
    assert score >= 70
    assert scam_type == "Phishing Link"
    labels = " ".join(f["label"].lower() for f in flags)
    assert "http://" in labels
    assert "'@'" in labels
    assert "high-risk" in labels


def test_otp_and_telegram_scam_message():
    msg = "URGENT: Your bank account will be suspended in 24 hours! Send your OTP code or message me on Telegram right now."
    flags, _, score, scam_type = scam._analyze_message(msg, None)
    assert score >= 55
    assert "OTP" in scam_type
    assert len(flags) >= 3


def test_scam_endpoint_rejects_unknown_citation_and_falls_back(monkeypatch):
    async def fake_search(q, warnings=None):
        return [{"url": "https://example.org/scam-alert", "title": "Scam Alert", "body": "Known fake support account.", "provider": "ddgs"}]

    async def bad_llm(prompt):
        return {
            "risk_level": "Low Risk",
            "risk_score": 5,
            "scam_type": "Safe",
            "headline": "Totally fine",
            "summary": "Confirmed by fake source S99.",
            "safe_next_steps": [],
            "stances": [],
        }

    monkeypatch.setattr(scam, "search_claim", fake_search)
    monkeypatch.setattr(scam, "_provider", lambda: ("gemini", "gemini"))
    monkeypatch.setattr(scam, "_json_completion", bad_llm)

    res = client.post("/api/scam-check", json={
        "content": "@maybank_support_my2",
        "official_reference": "Maybank",
        "mode": "account",
    })
    assert res.status_code == 200
    body = res.json()
    assert body["risk_level"] == "High Risk"
    assert body["warnings"]
    assert body["compare"]["official"] == "Maybank"


def test_smart_route_auto_detection():
    assert scam.decide_smart_route("The Apollo 11 mission landed humans on the Moon in July 1969.") == ("fact", "text")
    assert scam.decide_smart_route("https://en.wikipedia.org/wiki/Great_Wall_of_China") == ("fact", "url")
    assert scam.decide_smart_route("URGENT: Send your OTP code or move to Telegram within 24 hours.") == ("scam", "message")


def test_local_ml_judge_real_model():
    from app.pipeline.ml_judge import compute_agreement, predict_scam_ml
    spam_pred = predict_scam_ml("Congratulations! You have won a FREE £1000 cash prize. Text WIN to 85555 now to claim!")
    safe_pred = predict_scam_ml("Hey, are we still meeting for lunch at 12:30 today?")
    assert spam_pred is not None and safe_pred is not None
    assert spam_pred["label"] == "scam" and spam_pred["scam_probability"] >= 0.70
    assert safe_pred["label"] == "safe" and safe_pred["scam_probability"] <= 0.30
    assert compute_agreement("scam", "High Risk") == "agree"
    assert compute_agreement("safe", "High Risk") == "disagree"


def test_viral_fake_news_fcc_blackout():
    from app.pipeline.ml_judge import predict_news_judge
    hoax = (
        "BREAKING: Major Cell Carriers Confirm Nationwide 48-Hour Signal Blackout Starting Tonight at Midnight. "
        "According to leaked internal memos from the FCC, all networks will shut down for emergency grid calibration. "
        "Officials warn residents to withdraw cash immediately. "
        "'They don't want people panicking, so mainstream media is burying this,' an anonymous insider told DailyTruthWire24.com. "
        "SHARE THIS BEFORE IT GETS DELETED!!"
    )
    res = predict_news_judge(hoax, "Unverified")
    assert res is not None
    assert res["risk_level"] == "High Risk"
    assert res["label"] == "fake"
    assert res["fake_probability"] >= 0.70
    assert len(res["red_flags"]) >= 4
