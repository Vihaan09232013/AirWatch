# predict_tomorrow.py - uses the trained AI and the live data to predict tomorrow
# Run it once every evening (Task Scheduler can do this at 7 PM).

import datetime
import os
import sqlite3
import joblib
import pandas as pd
from config import DATABASE_FILE, SCHEMA_FILE

FOLDER = os.path.dirname(os.path.abspath(__file__))
MODEL_FILE = os.path.join(FOLDER, "airwatch_model.joblib")
FEATURES = ["aqi_today", "aqi_yesterday", "aqi_2_days_ago", "avg_last_3_days",
            "avg_last_7_days", "max_last_7_days", "month", "day_of_week"]


def aqi_class(aqi):
    return "GOOD" if aqi <= 50 else ("MODERATE" if aqi <= 100 else "SENSITIVE+")


con = sqlite3.connect(DATABASE_FILE)
with open(SCHEMA_FILE) as f:
    con.executescript(f.read())

# ---------- Step 1: one AQI number per day from our hourly readings ----------
# We use the highest hourly AQI of each day.
daily = pd.read_sql_query(
    "SELECT date_observed AS date, MAX(aqi) AS aqi FROM readings GROUP BY date_observed",
    con, parse_dates=["date"]).set_index("date")["aqi"]
today = pd.Timestamp(datetime.date.today())
if today not in daily.index:
    raise SystemExit("No readings saved for today yet. Is the collector running?")
print("Days of live data:", len(daily))


def aqi_on(days_ago):
    """AQI from 'days_ago' days ago. If we don't have that day yet, use today's."""
    day = today - pd.Timedelta(days=days_ago)
    return daily.get(day, daily[today])


last_7 = [aqi_on(n) for n in range(7)]
features = pd.DataFrame([{
    "aqi_today": aqi_on(0),
    "aqi_yesterday": aqi_on(1),
    "aqi_2_days_ago": aqi_on(2),
    "avg_last_3_days": sum(last_7[:3]) / 3,
    "avg_last_7_days": sum(last_7) / 7,
    "max_last_7_days": max(last_7),
    "month": today.month,
    "day_of_week": today.day_of_week,
}])[FEATURES]

# ---------- Step 2: ask the AI ----------
model = joblib.load(MODEL_FILE)
predicted = model.predict(features)[0]
confidence = max(model.predict_proba(features)[0])
tomorrow = (today + pd.Timedelta(days=1)).date().isoformat()
print(f"Today's AQI: {aqi_on(0)}  ->  Tomorrow ({tomorrow}): {predicted}  ({confidence:.0%} sure)")

# ---------- Step 3: save the prediction (only once per day) ----------
already = con.execute("SELECT COUNT(*) FROM predictions WHERE for_date = ?", (tomorrow,)).fetchone()[0]
if already == 0:
    con.execute("INSERT INTO predictions (made_on, for_date, predicted_class, confidence) VALUES (?, ?, ?, ?)",
                (today.date().isoformat(), tomorrow, predicted, round(float(confidence), 3)))
    print("Prediction saved.")
else:
    print("A prediction for tomorrow was already saved today.")

# ---------- Step 4: score old predictions now that those days have happened ----------
open_rows = con.execute(
    "SELECT id, for_date FROM predictions WHERE actual_class IS NULL AND for_date < ?",
    (today.date().isoformat(),)).fetchall()
for pred_id, for_date in open_rows:
    day = pd.Timestamp(for_date)
    if day in daily.index:
        con.execute("UPDATE predictions SET actual_class = ? WHERE id = ?", (aqi_class(daily[day]), pred_id))
con.commit()

# ---------- Step 5: the scorecard ----------
rows = con.execute(
    "SELECT for_date, predicted_class, actual_class FROM predictions ORDER BY for_date").fetchall()
print()
print("Scorecard:")
right = scored = 0
for for_date, pred, actual in rows:
    if actual is None:
        print(f"  {for_date}  predicted {pred:<11} -> waiting")
    else:
        scored += 1
        right += (pred == actual)
        print(f"  {for_date}  predicted {pred:<11} -> actual {actual:<11} {'RIGHT' if pred == actual else 'wrong'}")
if scored:
    print(f"Live accuracy so far: {right} of {scored} ({right / scored:.0%})")
con.close()