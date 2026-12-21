# database.py - everything that talks to the SQLite database

import sqlite3
from config import DATABASE_FILE, SCHEMA_FILE


def connect():
    """Open the database and make sure the tables exist."""
    con = sqlite3.connect(DATABASE_FILE)
    with open(SCHEMA_FILE) as f:
        con.executescript(f.read())
    return con


def already_saved(con, date, hour):
    """Check if we already saved the reading for this date and hour."""
    row = con.execute(
        "SELECT COUNT(*) FROM readings WHERE date_observed = ? AND hour_observed = ?",
        (date, hour),
    ).fetchone()
    return row[0] > 0


def save_reading(con, r):
    """Insert one reading into the readings table."""
    con.execute(
        """INSERT INTO readings
           (collected_at, date_observed, hour_observed, area, aqi_pm25, aqi_o3, aqi,
            category, temp_f, wind_mph, humidity, official_forecast_aqi)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (r["collected_at"], r["date"], r["hour"], r["area"], r["pm25"], r["o3"], r["aqi"],
         r["category"], r["temp_f"], r["wind_mph"], r["humidity"], r["forecast"]),
    )
    con.commit()