# check_data.py - show what the collector has saved so far

import sqlite3
from config import DATABASE_FILE

con = sqlite3.connect(DATABASE_FILE)
total = con.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
print("Readings saved:", total)
print()
print("Latest 10 readings:")
rows = con.execute(
    """SELECT date_observed, hour_observed, aqi_pm25, aqi_o3, aqi, category, temp_f, wind_mph
       FROM readings ORDER BY id DESC LIMIT 10"""
).fetchall()
for r in rows:
    print(f"{r[0]} {r[1]:>2}:00  PM2.5={r[2]}  O3={r[3]}  AQI={r[4]} {r[5]}  {r[6]}F  wind {r[7]} mph")
con.close()