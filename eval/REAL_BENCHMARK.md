# Real Public Dataset Report Card — AI Lab Fact & Scam Checker (`v13`)

- **Dataset:** UCI SMS Spam Collection (`5574` real labeled messages: `4827` safe, `747` scam/spam)
- **Evaluation split:** Stratified 80/20 holdout (`4459` train / **`1115` unseen test messages**)
- **Saved offline Judge 1 model:** `TF-IDF (word+char) + LogisticRegression` → `backend/app/ml/scam_model.joblib`

## 1. Model Comparison (Held-Out Test Set)

| Model | Accuracy | Precision | Recall | F1 | False Alarms (FP) | Missed (FN) |
|---|---:|---:|---:|---:|---:|---:|
| MultinomialNB | 98.7% | 97.9% | 92.0% | **94.8%** | 3 | 12 |
| LogisticRegression | 99.3% | 98.6% | 96.0% | **97.3%** | 2 | 6 |
| LinearSVC | 99.4% | 100.0% | 95.3% | **97.6%** | 0 | 7 |

## 2. Ablation: Rules vs Local ML vs Hybrid (`v13`)

| System | Accuracy | Precision | Recall (Scams Caught) | F1 | False Positive Rate |
|---|---:|---:|---:|---:|---:|
| Rules Only (heuristics) | 88.9% | 90.3% | 18.8% | **31.1%** | 0.31% |
| Local ML Only (LogisticRegression) | 99.3% | 98.6% | 96.0% | **97.3%** | 0.21% |
| Hybrid (Rules + LogisticRegression) | 99.3% | 98.6% | 96.0% | **97.3%** | 0.21% |

## 3. Hybrid Confusion Matrix (1,115 Unseen Messages)

| | Predicted Safe | Predicted Scam |
|---|---:|---:|
| **Actually Safe** | **964** (True Negatives) | 2 (False Alarms) |
| **Actually Scam** | 6 (Missed) | **143** (Caught!) |

## 4. Real Error Examples (Hybrid System)

### Missed Scams (False Negatives)
- `Hi ya babe x u 4goten bout me?' scammers getting smart..Though this is a regular vodafone no, if you respond you get further prem rate msg/subscription. Other n` *(ML prob: 0.083, rules: 0)*
- `ROMCAPspam Everyone around should be responding well to your presence since you are so warm and outgoing. You are bringing in a real breath of sunshine.` *(ML prob: 0.121, rules: 0)*
- `Sorry I missed your call let's talk when you have the time. I'm on 07090201529` *(ML prob: 0.05, rules: 0)*
- `Do you realize that in about 40 years, we'll have thousands of old ladies running around with tattoos?` *(ML prob: 0.032, rules: 0)*
- `For sale - arsenal dartboard. Good condition but no doubles or trebles!` *(ML prob: 0.127, rules: 0)*

### False Alarms (False Positives)
- `K..u also dont msg or reply to his msg..` *(ML prob: 0.518, rules: 0)*
- `We have sent JD for Customer Service cum Accounts Executive to ur mail id, For details contact us` *(ML prob: 0.51, rules: 35)*

> **Honest limitation:** SMS Spam Collection tests scam/spam messages (not social-media profile metadata or breaking news articles). Pair this report card with the live 15-case RAG fact-check benchmark (`eval/results_v10.json`: **86.7% accuracy, 5.2s avg, 100% uncertainty discipline**).
