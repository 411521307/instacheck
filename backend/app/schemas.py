from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, HttpUrl

Verdict = Literal["Supported", "Likely True", "Mixed", "Unverified", "Likely False", "Refuted"]


class CheckOptions(BaseModel):
    max_claims: int = Field(default=5, ge=1, le=10)
    force_refresh: bool = False


class CheckRequest(BaseModel):
    input_type: Literal["text", "url", "selection"] = "text"
    content: str = Field(min_length=1)
    source_url: HttpUrl | None = None
    options: CheckOptions = Field(default_factory=CheckOptions)


class FactCheck(BaseModel):
    publisher: str
    title: str
    rating: str
    url: HttpUrl


class Source(BaseModel):
    id: str
    title: str
    url: HttpUrl
    domain: str
    source_tier: Literal["high", "medium", "low", "unknown"]
    stance: Literal["supports", "refutes", "neutral"]
    snippet: str
    published_date: str | None = None


class ClaimResult(BaseModel):
    claim: str
    verdict: Verdict
    confidence: int = Field(ge=0, le=100)
    reasoning: str
    fact_checks: list[FactCheck] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)


class RedFlag(BaseModel):
    severity: Literal["high", "medium", "low"]
    label: str
    detail: str


class NewsJudge(BaseModel):
    model: str
    dataset: str
    label: Literal["fake", "real", "uncertain"]
    fake_probability: float = Field(ge=0.0, le=1.0)
    risk_level: Literal["Low Risk", "Suspicious", "High Risk"]
    red_flags: list[RedFlag] = Field(default_factory=list)
    agreement: Literal["agree", "disagree", "mixed", "n/a"] = "n/a"


class CheckResult(BaseModel):
    id: str
    cached: bool
    created_at: datetime
    input_summary: str
    overall_verdict: Verdict
    overall_confidence: int = Field(ge=0, le=100)
    skipped_opinions: list[str]
    processing_ms: int
    claims: list[ClaimResult]
    news_judge: NewsJudge | None = None
    warnings: list[str]


class HistoryItem(BaseModel):
    id: str
    created_at: datetime
    input_type: str
    input_summary: str
    overall_verdict: Verdict
    overall_confidence: int
    claim_count: int


class InvestigateRequest(BaseModel):
    claim: str = Field(min_length=3, max_length=1200)
    previous_summary: str | None = Field(default=None, max_length=1000)
    source_url: HttpUrl | None = None


class InvestigateResult(BaseModel):
    claim: str
    simple_verdict: Literal["Mostly True", "Mostly False", "Partly True", "Still Unclear"]
    headline: str
    summary: str
    sources: list[Source] = Field(default_factory=list)
    processing_ms: int
    warnings: list[str] = Field(default_factory=list)


class ScamCheckRequest(BaseModel):
    content: str = Field(min_length=2, max_length=6000)
    official_reference: str | None = Field(default=None, max_length=300)
    mode: Literal["auto", "account", "url", "message"] = "auto"


class AccountCompare(BaseModel):
    suspect: str
    official: str
    similarity_percent: int = Field(ge=0, le=100)
    verdict: str


class MLJudge(BaseModel):
    model: str
    dataset: str
    label: Literal["scam", "safe", "uncertain"]
    scam_probability: float = Field(ge=0.0, le=1.0)
    agreement: Literal["agree", "disagree", "mixed", "n/a"] = "n/a"


class ScamCheckResult(BaseModel):
    id: str
    created_at: datetime
    detected_mode: Literal["account", "url", "message"]
    risk_level: Literal["Low Risk", "Suspicious", "High Risk"]
    risk_score: int = Field(ge=0, le=100)
    scam_type: str
    headline: str
    summary: str
    compare: AccountCompare | None = None
    ml_judge: MLJudge | None = None
    red_flags: list[RedFlag] = Field(default_factory=list)
    safe_next_steps: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    processing_ms: int
    warnings: list[str] = Field(default_factory=list)


class SmartCheckRequest(BaseModel):
    content: str = Field(min_length=2, max_length=20000)
    official_reference: str | None = Field(default=None, max_length=300)
    source_url: HttpUrl | None = None
    max_claims: int = Field(default=3, ge=1, le=10)
    force_refresh: bool = False


class SmartCheckResult(BaseModel):
    kind: Literal["fact", "scam"]
    fact_result: CheckResult | None = None
    scam_result: ScamCheckResult | None = None
