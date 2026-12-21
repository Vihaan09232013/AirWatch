# collector.py - runs once: get air quality + weather, save it to the database.
# Windows Task Scheduler will run this every hour.

import datetime
import airnow
import weather
import database
from config import LOG_FILE, LATITUDE, LONGITUDE


def log(message):
    """Print a message and also add it to collector.log."""
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M}  {message}"
    print(line)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")


def collect_once():
    reading = airnow.get_current_aqi()
    if reading is None:
        log("No AirNow data right now. Will try again next hour.")
        return

    con = database.connect()
    if database.already_saved(con, reading["date"], reading["hour"]):
        log(f"Already saved {reading['date']} hour {reading['hour']}. Nothing new.")
        con.close()
        return

    # Weather and the official forecast are extras: if they fail, still save the AQI
    try:
        reading.update(weather.get_weather(LATITUDE, LONGITUDE))
    except Exception as e:
        log(f"Weather failed: {e}")
        reading.update({"temp_f": None, "wind_mph": None, "humidity": None})
    try:
        reading["forecast"] = airnow.get_official_forecast()
    except Exception as e:
        log(f"Forecast failed: {e}")
        reading["forecast"] = None

    reading["collected_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    database.save_reading(con, reading)
    con.close()
    log(f"Saved {reading['date']} hour {reading['hour']}: AQI {reading['aqi']} "
        f"({reading['category']}), {reading['temp_f']}F, wind {reading['wind_mph']} mph")


if __name__ == "__main__":
    try:
        collect_once()
    except Exception as e:
        log(f"ERROR: {e}")