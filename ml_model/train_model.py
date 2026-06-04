import pandas as pd
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report, roc_auc_score
import joblib
import os
from dotenv import load_dotenv

load_dotenv()

RANDOM_STATE = int(os.getenv("RANDOM_STATE", 42))
FEATURE_COLS = [
    "max_username_pct", "max_username_chars", "username_time_ms",
    "did_delete_retype", "max_pw_chars", "pw_time_ms",
    "time_to_first_keystroke_ms", "platform_ios"
]

df = pd.read_csv("ml_model/session_features.csv")
X = df[FEATURE_COLS]
y = df["label"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
)

model = Pipeline([
    ("scaler", StandardScaler()),
    ("clf", LogisticRegression(random_state=RANDOM_STATE, max_iter=1000))
])

model.fit(X_train, y_train)
y_pred = model.predict(X_test)
y_proba = model.predict_proba(X_test)[:, 1]

print("=== Model Performance ===")
print(classification_report(y_test, y_pred))
print(f"ROC-AUC: {roc_auc_score(y_test, y_proba):.4f}")

joblib.dump(model, "ml_model/model.pkl")
print("Model saved to ml_model/model.pkl")
