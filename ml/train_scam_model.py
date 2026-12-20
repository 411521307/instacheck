"""Train and benchmark the offline Local ML Scam/Spam Judge (v13).

Dataset: UCI SMS Spam Collection (public benchmark, 5,574 real labeled messages: ham vs spam).
Compares 3 real classifiers (MultinomialNB, LogisticRegression, LinearSVC) on a stratified
80/20 train/test split, saves the best model for live inference inside the backend, and
generates a real held-out Report Card comparing:
  - A. Heuristic Rules Only
  - B. Local ML Model Only
  - C. Hybrid (Rules + Local ML)
"""
from __future__ import annotations

import io
import json
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "ml" / "data"
MODEL_OUT = ROOT / "backend" / "app" / "ml" / "scam_model.joblib"
REPORT_JSON = ROOT / "eval" / "ml_benchmark_v13.json"
REPORT_MD = ROOT / "eval" / "REAL_BENCHMARK.md"

sys.path.insert(0, str(ROOT / "backend"))
from app.pipeline.scam import _analyze_message  # noqa: E402

UCI_ZIP_URL = "https://archive.ics.uci.edu/static/public/228/sms+spam+collection.zip"
FALLBACK_TSV_URL = "https://raw.githubusercontent.com/justmarkham/pycon-2016-tutorial/master/data/sms.tsv"


def download_sms_dataset() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tsv_path = DATA_DIR / "SMSSpamCollection.tsv"
    if tsv_path.exists() and tsv_path.stat().st_size > 100_000:
        return tsv_path
    try:
        print(f"Downloading UCI SMS Spam Collection from {UCI_ZIP_URL} ...")
        req = urllib.request.Request(UCI_ZIP_URL, headers={"User-Agent": "AILabFactChecker/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            blob = resp.read()
        with zipfile.ZipFile(io.BytesIO(blob)) as zf:
            raw = zf.read("SMSSpamCollection")
        tsv_path.write_bytes(raw)
        return tsv_path
    except Exception as exc:
        print(f"UCI download failed ({type(exc).__name__}); trying fallback mirror ...")
        req = urllib.request.Request(FALLBACK_TSV_URL, headers={"User-Agent": "AILabFactChecker/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            tsv_path.write_bytes(resp.read())
        return tsv_path


def load_rows(tsv_path: Path) -> tuple[list[str], list[int]]:
    texts: list[str] = []
    labels: list[int] = []
    for line in tsv_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split("\t", 1)
        if len(parts) != 2:
            continue
        lbl, txt = parts[0].strip().lower(), parts[1].strip()
        if lbl in {"ham", "spam"} and txt:
            texts.append(txt)
            labels.append(1 if lbl == "spam" else 0)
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
        ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=20000, sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=20000, sublinear_tf=True)),
    ])


def main() -> int:
    tsv_path = download_sms_dataset()
    texts, labels = load_rows(tsv_path)
    total = len(texts)
    spam_count = sum(labels)
    ham_count = total - spam_count
    print(f"Loaded {total} real messages ({ham_count} ham/safe, {spam_count} spam/scam).")

    X_train, X_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.2, random_state=42, stratify=labels
    )
    print(f"Split: {len(X_train)} train / {len(X_test)} held-out test (stratified 80/20).")

    candidates = {
        "MultinomialNB": Pipeline([("tfidf", make_features()), ("clf", MultinomialNB(alpha=0.2))]),
        "LogisticRegression": Pipeline([("tfidf", make_features()), ("clf", LogisticRegression(max_iter=1000, C=4.0, class_weight="balanced"))]),
        "LinearSVC": Pipeline([("tfidf", make_features()), ("clf", LinearSVC(C=1.0, class_weight="balanced"))]),
    }

    model_results: dict[str, dict] = {}
    best_name = ""
    best_f1 = -1.0
    best_pipe: Pipeline | None = None

    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test).tolist()
        m = metrics_dict(y_test, preds)
        model_results[name] = m
        print(f"  {name:20s} | acc={m['accuracy']:.1%} prec={m['precision']:.1%} rec={m['recall']:.1%} f1={m['f1']:.1%} fp={m['confusion_matrix']['fp']} fn={m['confusion_matrix']['fn']}")
        # Prefer probabilistic models (LogisticRegression/MultinomialNB) when F1 is within 0.005
        if name == "LogisticRegression" and m["f1"] >= best_f1 - 0.005:
            best_name, best_f1, best_pipe = name, m["f1"], pipe
        elif m["f1"] > best_f1:
            best_name, best_f1, best_pipe = name, m["f1"], pipe

    # Always prefer LogisticRegression if available and strong so we have calibrated predict_proba()
    lr_pipe = candidates["LogisticRegression"]
    lr_f1 = model_results["LogisticRegression"]["f1"]
    if lr_f1 >= 0.90:
        selected_name = "LogisticRegression"
        selected_pipe = lr_pipe
    else:
        selected_name = best_name
        selected_pipe = best_pipe  # type: ignore[assignment]

    # Save model artifact
    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    bundle = {
        "pipeline": selected_pipe,
        "model_name": f"TF-IDF (word+char) + {selected_name}",
        "dataset": "UCI SMS Spam Collection (5,574 real labeled messages)",
        "trained_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "test_metrics": model_results[selected_name],
        "has_proba": hasattr(selected_pipe, "predict_proba"),
    }
    joblib.dump(bundle, MODEL_OUT)
    print(f"\nSaved {bundle['model_name']} -> {MODEL_OUT}")

    # Ablation on the EXACT same held-out test set (1,115 real messages):
    #   A. Heuristic Rules Only (_analyze_message score >= 25)
    #   B. Local ML Only (selected model)
    #   C. Hybrid (Rules + Local ML): trigger scam if ML >= 0.50 OR rules score >= 45
    #      OR (ML >= 0.30 AND rules score >= 22)
    rules_preds: list[int] = []
    ml_preds: list[int] = []
    hybrid_preds: list[int] = []
    false_neg_examples: list[dict] = []
    false_pos_examples: list[dict] = []

    ml_probs = (
        selected_pipe.predict_proba(X_test)[:, 1].tolist()
        if hasattr(selected_pipe, "predict_proba")
        else [float(p) for p in selected_pipe.predict(X_test)]
    )

    for text, true_lbl, prob in zip(X_test, y_test, ml_probs):
        _, _, r_score, _ = _analyze_message(text, None)
        r_pred = 1 if r_score >= 25 else 0
        m_pred = 1 if prob >= 0.50 else 0
        h_pred = 1 if (prob >= 0.50 or r_score >= 45 or (prob >= 0.30 and r_score >= 22)) else 0
        rules_preds.append(r_pred)
        ml_preds.append(m_pred)
        hybrid_preds.append(h_pred)

        if true_lbl == 1 and h_pred == 0 and len(false_neg_examples) < 5:
            false_neg_examples.append({"text": text[:160], "ml_prob": round(prob, 3), "rules_score": r_score})
        if true_lbl == 0 and h_pred == 1 and len(false_pos_examples) < 5:
            false_pos_examples.append({"text": text[:160], "ml_prob": round(prob, 3), "rules_score": r_score})

    ablation = {
        "Rules Only (heuristics)": metrics_dict(y_test, rules_preds),
        f"Local ML Only ({selected_name})": metrics_dict(y_test, ml_preds),
        f"Hybrid (Rules + {selected_name})": metrics_dict(y_test, hybrid_preds),
    }

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "dataset": {
            "name": "UCI SMS Spam Collection",
            "source": UCI_ZIP_URL,
            "total": total,
            "ham_safe": ham_count,
            "spam_scam": spam_count,
            "train_size": len(X_train),
            "test_size": len(X_test),
        },
        "selected_model": bundle["model_name"],
        "classifier_comparison": model_results,
        "ablation": ablation,
        "sample_errors": {
            "missed_scams_fn": false_neg_examples,
            "false_alarms_fp": false_pos_examples,
        },
    }
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Write a clean, professor-ready Markdown Report Card
    lines = [
        "# Real Public Dataset Report Card — AI Lab Fact & Scam Checker (`v13`)",
        "",
        f"- **Dataset:** UCI SMS Spam Collection (`{total}` real labeled messages: `{ham_count}` safe, `{spam_count}` scam/spam)",
        f"- **Evaluation split:** Stratified 80/20 holdout (`{len(X_train)}` train / **`{len(X_test)}` unseen test messages**)",
        f"- **Saved offline Judge 1 model:** `{bundle['model_name']}` → `backend/app/ml/scam_model.joblib`",
        "",
        "## 1. Model Comparison (Held-Out Test Set)",
        "",
        "| Model | Accuracy | Precision | Recall | F1 | False Alarms (FP) | Missed (FN) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, m in model_results.items():
        cm = m["confusion_matrix"]
        lines.append(f"| {name} | {m['accuracy']:.1%} | {m['precision']:.1%} | {m['recall']:.1%} | **{m['f1']:.1%}** | {cm['fp']} | {cm['fn']} |")

    lines += [
        "",
        "## 2. Ablation: Rules vs Local ML vs Hybrid (`v13`)",
        "",
        "| System | Accuracy | Precision | Recall (Scams Caught) | F1 | False Positive Rate |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for label, m in ablation.items():
        lines.append(f"| {label} | {m['accuracy']:.1%} | {m['precision']:.1%} | {m['recall']:.1%} | **{m['f1']:.1%}** | {m['false_positive_rate']:.2%} |")

    h_cm = ablation[f"Hybrid (Rules + {selected_name})"]["confusion_matrix"]
    lines += [
        "",
        "## 3. Hybrid Confusion Matrix (1,115 Unseen Messages)",
        "",
        "| | Predicted Safe | Predicted Scam |",
        "|---|---:|---:|",
        f"| **Actually Safe** | **{h_cm['tn']}** (True Negatives) | {h_cm['fp']} (False Alarms) |",
        f"| **Actually Scam** | {h_cm['fn']} (Missed) | **{h_cm['tp']}** (Caught!) |",
        "",
        "## 4. Real Error Examples (Hybrid System)",
        "",
        "### Missed Scams (False Negatives)",
    ]
    for e in false_neg_examples or [{"text": "None", "ml_prob": 0, "rules_score": 0}]:
        lines.append(f"- `{e['text']}` *(ML prob: {e['ml_prob']}, rules: {e['rules_score']})*")
    lines.append("")
    lines.append("### False Alarms (False Positives)")
    for e in false_pos_examples or [{"text": "None", "ml_prob": 0, "rules_score": 0}]:
        lines.append(f"- `{e['text']}` *(ML prob: {e['ml_prob']}, rules: {e['rules_score']})*")

    lines += [
        "",
        "> **Honest limitation:** SMS Spam Collection tests scam/spam messages (not social-media profile metadata or breaking news articles). Pair this report card with the live 15-case RAG fact-check benchmark (`eval/results_v10.json`: **86.7% accuracy, 5.2s avg, 100% uncertainty discipline**).",
        "",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote Report Card -> {REPORT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
