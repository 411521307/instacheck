# Real Fake-News Dataset Report Card (Expanded Multi-Dataset Training)

- **Training set:** `12349` real items (`5065` full articles + `7284` LIAR short claims)
- **Held-out test set:** `2068` unseen items (`1267` articles + `801` short claims)
- **Selected model:** `TF-IDF (1-3w + 3-5c) + LogisticRegression` → `backend/app/ml/news_model.joblib`

| Model | Combined Acc | Combined F1 | Full Articles Acc | Full Articles F1 | Short Claims Acc |
|---|---:|---:|---:|---:|---:|
| MultinomialNB | 81.2% | **79.2%** | 92.7% | 92.8% | 63.0% |
| LogisticRegression | 82.2% | **80.8%** | 94.1% | 94.0% | 63.4% |
| CalibratedLinearSVC | 80.4% | **77.9%** | 90.3% | 89.9% | 64.8% |

## Confusion Matrix on Unseen Full Articles (LogisticRegression)

| | Predicted Real | Predicted Fake |
|---|---:|---:|
| **Actually Real** | **604** (TN) | 31 (False Alarms) |
| **Actually Fake** | 44 (Missed) | **588** (Caught!) |
