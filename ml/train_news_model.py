"""Train and benchmark the offline Local ML Fake-News Judge.

Dataset: George McIntire's Fake or Real News dataset (~6,335 real labeled articles: REAL vs FAKE).
Trains MultinomialNB, LogisticRegression, and LinearSVC on a stratified 80/20 split,
saves the calibrated LogisticRegression model to backend/app/ml/news_model.joblib,
and writes eval/NEWS_BENCHMARK.md.
"""
from __future__ import annotations

import csv
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "ml" / "data" / "fake_or_real_news.csv"
MODEL_OUT = ROOT / "backend" / "app" / "ml" / "news_model.joblib"
REPORT_JSON = ROOT / "eval" / "news_benchmark.json"
REPORT_MD = ROOT / "eval" / "NEWS_BENCHMARK.md"

DATASET_URL = "https://raw.githubusercontent.com/lutzhamel/fake-news/master/data/fake_or_real_news.csv"


def download_dataset() -> Path:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DATA_PATH.exists() and DATA_PATH.stat().st_size > 1_000_000:
        return DATA_PATH
    print(f"Downloading Fake/Real News dataset from {DATASET_URL} ...")
    req = urllib.request.Request(DATASET_URL, headers={"User-Agent": "InstaCheck/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        DATA_PATH.write_bytes(resp.read())
    return DATA_PATH


def load_rows(csv_path: Path) -> tuple[list[str], list[int]]:
    csv.field_size_limit(min(sys.maxsize, 10_000_000))
    texts: list[str] = []
    labels: list[int] = []
    with csv_path.open("r", encoding="utf-8", errors="ignore", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            title = (row.get("title") or "").strip()
            body = (row.get("text") or "").strip()
            lbl = (row.get("label") or "").strip().upper()
            combined = f"{title}\n{body}".strip()
            if lbl in {"FAKE", "REAL"} and len(combined) > 30:
                texts.append(combined[:6000])
                labels.append(1 if lbl == "FAKE" else 0)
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
        ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=35000, sublinear_tf=True, stop_words="english")),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4), min_df=5, max_features=20000, sublinear_tf=True)),
    ])


def main() -> int:
    path = download_dataset()
    texts, labels = load_rows(path)
    total = len(texts)
    fake_count = sum(labels)
    real_count = total - fake_count
    print(f"Loaded {total} articles ({real_count} REAL, {fake_count} FAKE).")

    X_train, X_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.2, random_state=42, stratify=labels
    )
    print(f"Split: {len(X_train)} train / {len(X_test)} held-out test (80/20 stratified).")

    candidates = {
        "MultinomialNB": Pipeline([("tfidf", make_features()), ("clf", MultinomialNB(alpha=0.2))]),
        "LogisticRegression": Pipeline([("tfidf", make_features()), ("clf", LogisticRegression(max_iter=1000, C=3.0))]),
        "LinearSVC": Pipeline([("tfidf", make_features()), ("clf", LinearSVC(C=1.0))]),
    }

    results: dict[str, dict] = {}
    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test).tolist()
        m = metrics_dict(y_test, preds)
        results[name] = m
        cm = m["confusion_matrix"]
        print(f"  {name:20s} | acc={m['accuracy']:.1%} prec={m['precision']:.1%} rec={m['recall']:.1%} f1={m['f1']:.1%} fp={cm['fp']} fn={cm['fn']}")

    selected_name = "LogisticRegression"
    selected_pipe = candidates[selected_name]
    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    bundle = {
        "pipeline": selected_pipe,
        "model_name": f"TF-IDF (word+char) + {selected_name}",
        "dataset": f"Fake/Real News Dataset ({total} articles)",
        "trained_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "test_metrics": results[selected_name],
        "has_proba": True,
    }
    joblib.dump(bundle, MODEL_OUT)
    print(f"\nSaved {bundle['model_name']} -> {MODEL_OUT}")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "dataset": {"name": "Fake or Real News (McIntire)", "source": DATASET_URL, "total": total, "real": real_count, "fake": fake_count, "train_size": len(X_train), "test_size": len(X_test)},
        "selected_model": bundle["model_name"],
        "classifier_comparison": results,
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lr_cm = results[selected_name]["confusion_matrix"]
    lines = [
        "# Real Fake-News Dataset Report Card",
        "",
        f"- **Dataset:** Fake or Real News (`{total}` labeled articles: `{real_count}` real, `{fake_count}` fake)",
        f"- **Evaluation split:** Stratified 80/20 holdout (`{len(X_train)}` train / **`{len(X_test)}` unseen articles**)",
        f"- **Saved offline model:** `{bundle['model_name']}` → `backend/app/ml/news_model.joblib`",
        "",
        "| Model | Accuracy | Precision | Recall (Fakes Caught) | F1 | False Alarms (FP) | Missed (FN) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, m in results.items():
        cm = m["confusion_matrix"]
        lines.append(f"| {name} | {m['accuracy']:.1%} | {m['precision']:.1%} | {m['recall']:.1%} | **{m['f1']:.1%}** | {cm['fp']} | {cm['fn']} |")

    lines += [
        "",
        "## Confusion Matrix (LogisticRegression on Unseen Articles)",
        "",
        "| | Predicted Real | Predicted Fake |",
        "|---|---:|---:|",
        f"| **Actually Real** | **{lr_cm['tn']}** (True Negatives) | {lr_cm['fp']} (False Alarms) |",
        f"| **Actually Fake** | {lr_cm['fn']} (Missed) | **{lr_cm['tp']}** (Fakes Caught) |",
        "",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote Report Card -> {REPORT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
