"""Train and benchmark an expanded offline Fake-News ML Judge (v2).

Combines TWO real public datasets:
  1. Fake or Real News (McIntire): ~6,332 full-length labeled news articles (REAL vs FAKE)
  2. LIAR Dataset (Wang, ACL 2017): ~11,500 short real-world claims (true/mostly-true vs false/pants-fire)

Evaluates honestly on BOTH held-out test splits (long articles + short claims) and saves
the stronger calibrated classifier to backend/app/ml/news_model.joblib.
"""
from __future__ import annotations

import csv
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "ml" / "data"
MCINTIRE_PATH = DATA_DIR / "fake_or_real_news.csv"
LIAR_TRAIN_PATH = DATA_DIR / "liar_train.tsv"
LIAR_VALID_PATH = DATA_DIR / "liar_valid.tsv"
LIAR_TEST_PATH = DATA_DIR / "liar_test.tsv"

MODEL_OUT = ROOT / "backend" / "app" / "ml" / "news_model.joblib"
REPORT_JSON = ROOT / "eval" / "news_benchmark.json"
REPORT_MD = ROOT / "eval" / "NEWS_BENCHMARK.md"

MCINTIRE_URL = "https://raw.githubusercontent.com/lutzhamel/fake-news/master/data/fake_or_real_news.csv"
LIAR_BASE = "https://raw.githubusercontent.com/thiagorainmaker77/liar_dataset/master"


def ensure_file(path: Path, url: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 10_000:
        return path
    print(f"Downloading {path.name} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "InstaCheck/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        path.write_bytes(resp.read())
    return path


def load_mcintire(path: Path) -> tuple[list[str], list[int]]:
    csv.field_size_limit(min(sys.maxsize, 10_000_000))
    texts, labels = [], []
    with path.open("r", encoding="utf-8", errors="ignore", newline="") as fh:
        for row in csv.DictReader(fh):
            combined = f"{(row.get('title') or '').strip()}\n{(row.get('text') or '').strip()}".strip()
            lbl = (row.get("label") or "").strip().upper()
            if lbl in {"FAKE", "REAL"} and len(combined) > 30:
                texts.append(combined[:6000])
                labels.append(1 if lbl == "FAKE" else 0)
    return texts, labels


def load_liar(path: Path) -> tuple[list[str], list[int]]:
    # Binary clear split: false / pants-fire -> 1 (FAKE), true / mostly-true -> 0 (REAL)
    # Skip ambiguous half-true / barely-true so training labels stay clean.
    texts, labels = [], []
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        cols = line.split("\t")
        if len(cols) < 3:
            continue
        lbl = cols[1].strip().lower()
        stmt = cols[2].strip()
        if len(stmt) < 15:
            continue
        if lbl in {"false", "pants-fire"}:
            texts.append(stmt)
            labels.append(1)
        elif lbl in {"true", "mostly-true"}:
            texts.append(stmt)
            labels.append(0)
    return texts, labels


def metrics_dict(y_true: list[int], y_pred: list[int]) -> dict:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "false_positive_rate": round(float(fpr), 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def make_features() -> FeatureUnion:
    return FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 3), min_df=2, max_features=50000, sublinear_tf=True, stop_words="english")),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=4, max_features=30000, sublinear_tf=True)),
    ])


def main() -> int:
    mc_path = ensure_file(MCINTIRE_PATH, MCINTIRE_URL)
    lt_path = ensure_file(LIAR_TRAIN_PATH, f"{LIAR_BASE}/train.tsv")
    lv_path = ensure_file(LIAR_VALID_PATH, f"{LIAR_BASE}/valid.tsv")
    le_path = ensure_file(LIAR_TEST_PATH, f"{LIAR_BASE}/test.tsv")

    mc_x, mc_y = load_mcintire(mc_path)
    mc_tr_x, mc_te_x, mc_tr_y, mc_te_y = train_test_split(mc_x, mc_y, test_size=0.2, random_state=42, stratify=mc_y)

    liar_tr_x, liar_tr_y = load_liar(lt_path)
    liar_va_x, liar_va_y = load_liar(lv_path)
    liar_te_x, liar_te_y = load_liar(le_path)

    X_train = mc_tr_x + liar_tr_x + liar_va_x
    y_train = mc_tr_y + liar_tr_y + liar_va_y
    X_test_all = mc_te_x + liar_te_x
    y_test_all = mc_te_y + liar_te_y

    print(f"Training pool: {len(X_train)} items (McIntire articles: {len(mc_tr_x)}, LIAR claims: {len(liar_tr_x) + len(liar_va_x)})")
    print(f"Held-out test: {len(X_test_all)} unseen items (Articles: {len(mc_te_x)}, Short claims: {len(liar_te_x)})")

    candidates = {
        "MultinomialNB": Pipeline([("tfidf", make_features()), ("clf", MultinomialNB(alpha=0.2))]),
        "LogisticRegression": Pipeline([("tfidf", make_features()), ("clf", LogisticRegression(max_iter=1000, C=3.0))]),
        "CalibratedLinearSVC": Pipeline([("tfidf", make_features()), ("clf", CalibratedClassifierCV(LinearSVC(C=0.8), cv=3))]),
    }

    results: dict[str, dict] = {}
    best_name = ""
    best_f1 = -1.0
    best_pipe: Pipeline | None = None

    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        m_all = metrics_dict(y_test_all, pipe.predict(X_test_all).tolist())
        m_art = metrics_dict(mc_te_y, pipe.predict(mc_te_x).tolist())
        m_clm = metrics_dict(liar_te_y, pipe.predict(liar_te_x).tolist())
        results[name] = {"combined": m_all, "articles": m_art, "short_claims": m_clm}
        print(f"  {name:20s} | Combined acc={m_all['accuracy']:.1%} f1={m_all['f1']:.1%} | Articles acc={m_art['accuracy']:.1%} f1={m_art['f1']:.1%} | Claims acc={m_clm['accuracy']:.1%} f1={m_clm['f1']:.1%}")
        if m_all["f1"] > best_f1:
            best_name, best_f1, best_pipe = name, m_all["f1"], pipe

    assert best_pipe is not None
    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    bundle = {
        "pipeline": best_pipe,
        "model_name": f"TF-IDF (1-3w + 3-5c) + {best_name}",
        "dataset": f"McIntire + LIAR ({len(X_train)} train / {len(X_test_all)} test)",
        "trained_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "test_metrics": results[best_name]["combined"],
        "has_proba": True,
    }
    joblib.dump(bundle, MODEL_OUT)
    print(f"\nSaved {bundle['model_name']} -> {MODEL_OUT}")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "datasets": {
            "mcintire_articles": len(mc_x),
            "liar_clear_claims": len(liar_tr_x) + len(liar_va_x) + len(liar_te_x),
            "train_total": len(X_train),
            "test_total": len(X_test_all),
        },
        "selected_model": bundle["model_name"],
        "results": results,
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")

    sel = results[best_name]
    cm_art = sel["articles"]["confusion_matrix"]
    lines = [
        "# Real Fake-News Dataset Report Card (Expanded Multi-Dataset Training)",
        "",
        f"- **Training set:** `{len(X_train)}` real items (`{len(mc_tr_x)}` full articles + `{len(liar_tr_x) + len(liar_va_x)}` LIAR short claims)",
        f"- **Held-out test set:** `{len(X_test_all)}` unseen items (`{len(mc_te_x)}` articles + `{len(liar_te_x)}` short claims)",
        f"- **Selected model:** `{bundle['model_name']}` → `backend/app/ml/news_model.joblib`",
        "",
        "| Model | Combined Acc | Combined F1 | Full Articles Acc | Full Articles F1 | Short Claims Acc |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, r in results.items():
        lines.append(
            f"| {name} | {r['combined']['accuracy']:.1%} | **{r['combined']['f1']:.1%}** | "
            f"{r['articles']['accuracy']:.1%} | {r['articles']['f1']:.1%} | {r['short_claims']['accuracy']:.1%} |"
        )
    lines += [
        "",
        f"## Confusion Matrix on Unseen Full Articles ({best_name})",
        "",
        "| | Predicted Real | Predicted Fake |",
        "|---|---:|---:|",
        f"| **Actually Real** | **{cm_art['tn']}** (TN) | {cm_art['fp']} (False Alarms) |",
        f"| **Actually Fake** | {cm_art['fn']} (Missed) | **{cm_art['tp']}** (Caught!) |",
        "",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote Report Card -> {REPORT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
