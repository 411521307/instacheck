# Real Fake-News Dataset Report Card

- **Dataset:** Fake or Real News (`6332` labeled articles: `3171` real, `3161` fake)
- **Evaluation split:** Stratified 80/20 holdout (`5065` train / **`1267` unseen articles**)
- **Saved offline model:** `TF-IDF (word+char) + LogisticRegression` → `backend/app/ml/news_model.joblib`

| Model | Accuracy | Precision | Recall (Fakes Caught) | F1 | False Alarms (FP) | Missed (FN) |
|---|---:|---:|---:|---:|---:|---:|
| MultinomialNB | 93.6% | 92.7% | 94.6% | **93.7%** | 47 | 34 |
| LogisticRegression | 95.6% | 94.0% | 97.3% | **95.7%** | 39 | 17 |
| LinearSVC | 96.7% | 95.7% | 97.8% | **96.7%** | 28 | 14 |

## Confusion Matrix (LogisticRegression on Unseen Articles)

| | Predicted Real | Predicted Fake |
|---|---:|---:|
| **Actually Real** | **596** (True Negatives) | 39 (False Alarms) |
| **Actually Fake** | 17 (Missed) | **615** (Fakes Caught) |
