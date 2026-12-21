# prepare_data.py - turns 5 years of EPA data into a training table for AirWatch
#
# Input:  the EPA files in the "data" folder (daily_aqi_by_county_2021.csv ... 2025.csv)
# Output: training_data.csv  (one row per day: what we knew that day + tomorrow's answer)

import glob
import os
import pandas as pd

FOLDER = os.path.dirname(os.path.abspath(__file__))
DATA_FOLDER = os.path.join(FOLDER, "data")
OUTPUT_FILE = os.path.join(FOLDER, "training_data.csv")

STATE = "New Jersey"
COUNTY = "Middlesex"     # Middlesex County, NJ (Monroe Township, ZIP 08831)


def aqi_class(aqi):
    """Group an AQI number into the 3 classes AirWatch predicts."""
    if aqi <= 50:
        return "GOOD"
    elif aqi <= 100:
        return "MODERATE"
    else:
        return "SENSITIVE+"


# ---------- Step 1: read all the EPA files ----------
files = sorted(glob.glob(os.path.join(DATA_FOLDER, "daily_aqi_by_county_*.csv")))
print("Files found:", len(files))
for f in files:
    print("  ", os.path.basename(f))
if len(files) == 0:
    raise SystemExit("No files found. Put the CSV files inside the 'data' folder.")

all_data = pd.concat([pd.read_csv(f) for f in files])
all_data.columns = [c.strip().lower() for c in all_data.columns]   # 'county Name' -> 'county name'
print("Rows in all files:", len(all_data))

# ---------- Step 2: keep only our county ----------
# Careful: there is also a Middlesex County in Massachusetts and in Connecticut!
ours = all_data[(all_data["state name"] == STATE) & (all_data["county name"] == COUNTY)]
print(f"Rows for {COUNTY} County, {STATE}:", len(ours))
if len(ours) == 0:
    raise SystemExit("No rows for our county. Check the spelling of STATE and COUNTY.")

daily = ours[["date", "aqi"]].copy()
daily["date"] = pd.to_datetime(daily["date"])
daily = daily.drop_duplicates("date").sort_values("date").set_index("date")

# Make one row for EVERY calendar day, so "yesterday" really means yesterday.
# Days with no data become empty (NaN).
all_days = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
daily = daily.reindex(all_days)
print("Days from", all_days[0].date(), "to", all_days[-1].date(), "| missing days:", daily["aqi"].isna().sum())

# ---------- Step 3: build the features (what we know on each day) ----------
# Fill short gaps (1 or 2 missing days) using the days around them.
# Longer gaps stay empty, and those days are left out.
aqi = daily["aqi"].interpolate(limit=2, limit_area="inside")
table = pd.DataFrame(index=daily.index)
table["aqi_today"] = aqi
table["aqi_yesterday"] = aqi.shift(1)
table["aqi_2_days_ago"] = aqi.shift(2)
table["avg_last_3_days"] = aqi.rolling(3).mean()
table["avg_last_7_days"] = aqi.rolling(7).mean()
table["max_last_7_days"] = aqi.rolling(7).max()
table["month"] = table.index.month
table["day_of_week"] = table.index.day_of_week        # 0 = Monday ... 6 = Sunday

# ---------- Step 4: the answer we want to predict: TOMORROW's class ----------
# We only learn from REAL measurements of tomorrow, never filled-in ones.
table["aqi_tomorrow"] = daily["aqi"].shift(-1)
table = table.dropna()                                 # drop days with any missing value
table["tomorrow_class"] = table["aqi_tomorrow"].apply(aqi_class)

table.index.name = "date"
table.to_csv(OUTPUT_FILE)
print()
print("Training rows saved:", len(table), "->", os.path.basename(OUTPUT_FILE))
print("How many days of each class tomorrow:")
print(table["tomorrow_class"].value_counts().to_string())