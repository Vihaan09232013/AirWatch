# dashboard.py - the AirWatch app: shows the live data, tomorrow's prediction and the scorecard
# Start it with:   python -m streamlit run dashboard.py
# It also runs online on Streamlit Community Cloud, reading the copy of airwatch.db on GitHub.

import os
import sqlite3
from pathlib import Path
import joblib
import pandas as pd
import streamlit as st

st.set_page_config(page_title="AirWatch", page_icon="🌤️", layout="wide")   # must come first

FOLDER = os.path.dirname(os.path.abspath(__file__))
DATABASE_FILE = os.path.join(FOLDER, "airwatch.db")
TOWN = "Monroe Township, NJ"
ZIP_CODE = "08831"
MODEL_FILE = os.path.join(FOLDER, "airwatch_model.joblib")
FEATURES = ["aqi_today", "aqi_yesterday", "aqi_2_days_ago", "avg_last_3_days",
            "avg_last_7_days", "max_last_7_days", "month", "day_of_week"]

# Colour and advice for each class (EPA colours: green, yellow, orange)
STYLE = {
    "GOOD": ("#00A651", "✅ Air should be clean. Fine for outdoor recess, sports practice and walking to school."),
    "MODERATE": ("#E6B800", "⚠️ Fine for most people. People who are very sensitive to air pollution "
                            "should take it easy during long outdoor activities."),
    "SENSITIVE+": ("#FF7E00", "🚨 Unhealthy for sensitive groups. People with asthma or heart or lung problems, "
                              "children and older adults should limit long or hard outdoor activity."),
}


# ---------- Step 1: read the data (read-only, so the dashboard can never change it) ----------
@st.cache_data(ttl=300)      # keep the data for 5 minutes, then read it again
def load(query):
    if not os.path.exists(DATABASE_FILE):
        return pd.DataFrame()
    con = sqlite3.connect(Path(DATABASE_FILE).as_uri() + "?mode=ro", uri=True)
    try:
        return pd.read_sql_query(query, con)
    except Exception:             # the table does not exist yet
        return pd.DataFrame()
    finally:
        con.close()


readings = load("SELECT * FROM readings ORDER BY date_observed, hour_observed")
predictions = load("SELECT * FROM predictions ORDER BY for_date")
alerts = load("SELECT * FROM alerts_sent ORDER BY for_date")

# ---------- Step 2: the page title ----------
st.title("🌤️ AirWatch")
st.caption(f"Tomorrow's air quality for {TOWN} (ZIP {ZIP_CODE}), predicted by machine learning")
if st.button("🔄 Refresh"):       # read the newest data straight away
    st.cache_data.clear()
    st.rerun()

if readings.empty:
    st.warning("No readings yet. Is the collector running?")
    st.stop()

# ---------- Step 3: tomorrow's prediction (the big coloured box) ----------
if predictions.empty:
    st.info("No prediction yet. Run predict_tomorrow.py.")
else:
    latest = predictions.iloc[-1]
    colour, advice = STYLE[latest["predicted_class"]]
    day = pd.Timestamp(latest["for_date"]).strftime("%A, %B %d")
    st.markdown(
        f"""<div style="background:{colour};color:white;padding:24px;border-radius:14px">
        <div style="font-size:18px">Prediction for {day}</div>
        <div style="font-size:44px;font-weight:bold">{latest['predicted_class']}</div>
        <div style="font-size:18px">The AI is {latest['confidence']:.0%} sure</div>
        </div>""", unsafe_allow_html=True)
    st.write(advice)

# ---------- Step 4: right now ----------
st.subheader("Right Now")
now = readings.iloc[-1]
today_rows = readings[readings["date_observed"] == now["date_observed"]]
col1, col2, col3, col4 = st.columns(4)
col1.metric("Latest AQI", int(now["aqi"]), help=f"Hour {int(now['hour_observed'])}:00, {now['area']}")
col2.metric("Today's highest AQI", int(today_rows["aqi"].max()))
weather = readings.dropna(subset=["temp_f"])       # the newest reading that has weather
if weather.empty:
    col3.metric("Temperature", "–")
    col4.metric("Wind", "–")
else:
    w = weather.iloc[-1]
    col3.metric("Temperature", f"{w['temp_f']:.0f} °F")
    col4.metric("Wind", "–" if pd.isna(w["wind_mph"]) else f"{w['wind_mph']:.0f} mph")
st.caption(f"Last reading: {now['date_observed']} at {int(now['hour_observed'])}:00 (New Jersey time)")
if pd.notna(now["official_forecast_aqi"]):
    st.caption(f"EPA's official forecast for tomorrow: AQI {int(now['official_forecast_aqi'])}")

# ---------- Step 5: charts ----------
left, right = st.columns(2)
with left:
    st.subheader("Today, Hour by Hour")
    st.line_chart(today_rows.set_index("hour_observed")["aqi"], x_label="Hour", y_label="AQI")
with right:
    st.subheader("Highest AQI Each Day")
    daily = readings.groupby("date_observed")["aqi"].max().tail(30)
    st.bar_chart(daily, x_label="Date", y_label="AQI")

# ---------- Step 6: the scorecard ----------
st.subheader("Scorecard: Was the AI Right?")
scored = predictions.dropna(subset=["actual_class"])
if scored.empty:
    st.write("Nothing to score yet. Each prediction is checked the day after it comes true.")
else:
    right_count = int((scored["predicted_class"] == scored["actual_class"]).sum())
    st.metric("Live accuracy", f"{right_count / len(scored):.0%}", help=f"{right_count} right out of {len(scored)}")
table = predictions[["for_date", "predicted_class", "confidence", "actual_class"]].copy()
table["confidence"] = (table["confidence"] * 100).round().astype(int).astype(str) + "%"
table["result"] = table.apply(
    lambda r: "⏳ waiting" if pd.isna(r["actual_class"])
    else ("✅ right" if r["predicted_class"] == r["actual_class"] else "❌ wrong"), axis=1)
table["actual_class"] = table["actual_class"].fillna("–")
table.columns = ["Day", "Predicted", "Sure", "Actual", "Result"]
st.dataframe(table.iloc[::-1], hide_index=True)

# ---------- Step 7: how the AI decides ----------
st.subheader("Which Clues the AI Uses Most")
if os.path.exists(MODEL_FILE):
    model = joblib.load(MODEL_FILE)
    names = ["AQI today", "AQI yesterday", "AQI 2 days ago", "Average, last 3 days",
             "Average, last 7 days", "Highest, last 7 days", "Month", "Day of the week"]
    clues = pd.DataFrame({"Clue": names, "Importance (%)": model.feature_importances_ * 100})
    st.bar_chart(clues, x="Clue", y="Importance (%)", horizontal=True, sort="-Importance (%)")

# ---------- Step 8: email alerts ----------
st.subheader("Email Alerts")
if alerts.empty:
    st.write("No alerts sent yet.")
else:
    last = alerts.iloc[-1]
    st.write(f"📧 Evening alerts sent so far: {len(alerts)}. "
             f"Last one: for {last['for_date']}, to {int(last['recipients'])} families.")

st.caption("A student science project. Data: U.S. EPA AirNow (preliminary) and the National Weather Service.")