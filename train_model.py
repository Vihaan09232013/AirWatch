# train_model.py - trains the AirWatch AI and tests it on a year it has never seen

import os
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix

FOLDER = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(FOLDER, "training_data.csv")
MODEL_FILE = os.path.join(FOLDER, "airwatch_model.joblib")

FEATURES = ["aqi_today", "aqi_yesterday", "aqi_2_days_ago", "avg_last_3_days",
            "avg_last_7_days", "max_last_7_days", "month", "day_of_week"]
CLASSES = ["GOOD", "MODERATE", "SENSITIVE+"]
TEST_YEAR = 2025          # we hide 2025 from the model and test on it

table = pd.read_csv(DATA_FILE, parse_dates=["date"])

# ---------- Step 1: split by TIME, not randomly ----------
# Train on the past (2021-2024), test on the "future" (2025).
train = table[table["date"].dt.year < TEST_YEAR]
test = table[table["date"].dt.year == TEST_YEAR]
print("Training days:", len(train), "| Testing days:", len(test))

# ---------- Step 2: the simple guess to beat ----------
# "Tomorrow will be the same class as today."
def aqi_class(aqi):
    return "GOOD" if aqi <= 50 else ("MODERATE" if aqi <= 100 else "SENSITIVE+")

simple_guess = test["aqi_today"].apply(aqi_class)
simple_accuracy = accuracy_score(test["tomorrow_class"], simple_guess)

# ---------- Step 3: train the AI ----------
model = RandomForestClassifier(n_estimators=200, max_depth=6,
                               class_weight="balanced", random_state=42)
model.fit(train[FEATURES], train["tomorrow_class"])

# ---------- Step 4: test it on 2025 ----------
predictions = model.predict(test[FEATURES])
ai_accuracy = accuracy_score(test["tomorrow_class"], predictions)

print()
print(f"Simple guess accuracy: {simple_accuracy:.1%}")
print(f"AirWatch AI accuracy:  {ai_accuracy:.1%}")

# ---------- Step 5: where did it go right and wrong? ----------
print()
print("Confusion matrix (rows = what really happened, columns = what the AI predicted):")
matrix = confusion_matrix(test["tomorrow_class"], predictions, labels=CLASSES)
print(pd.DataFrame(matrix, index=CLASSES, columns=CLASSES).to_string())

bad_days = (test["tomorrow_class"] == "SENSITIVE+").sum()
caught = ((test["tomorrow_class"] == "SENSITIVE+") & (predictions == "SENSITIVE+")).sum()
print()
print(f"Unhealthy (SENSITIVE+) days in {TEST_YEAR}: {bad_days}, warned in advance: {caught}")

# ---------- Step 6: what did the AI pay attention to? ----------
print()
print("Most important clues:")
importance = pd.Series(model.feature_importances_, index=FEATURES).sort_values(ascending=False)
for name, value in importance.items():
    print(f"  {name:<16} {value:.0%}")

# ---------- Step 7: save the trained AI ----------
model.fit(table[FEATURES], table["tomorrow_class"])     # final model learns from ALL years
joblib.dump(model, MODEL_FILE)
print()
print("Model saved ->", os.path.basename(MODEL_FILE))