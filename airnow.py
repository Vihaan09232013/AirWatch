# airnow.py - asks the EPA's AirNow API for air quality
# (Uses AirNow's new 2026 web services. The old ones were retired on Oct 1, 2026.)

import datetime
import requests
from config import ZIP_CODE, get_api_key

BASE_URL = "https://www.airnowapi.org/aq"


def get_json(path):
    """Ask AirNow for data and return the JSON answer."""
    params = {"format": "application/json", "zipCode": ZIP_CODE, "API_KEY": get_api_key()}
    response = requests.get(BASE_URL + path, params=params, timeout=30)
    response.raise_for_status()          # stop with an error if the request failed
    data = response.json()
    if isinstance(data, dict) and "WebServiceError" in data:
        raise Exception(data["WebServiceError"])   # AirNow sent an error message
    return data


def lower_keys(record):
    """Make every field name lowercase, so 'nowcastAQI' and 'NowcastAQI' both work."""
    return {key.lower(): value for key, value in record.items()}


def to_date(text):
    """Turn a date like '2026-12-13' or '12/13/2026' into '2026-12-13'."""
    text = str(text).strip()[:10]
    for pattern in ["%Y-%m-%d", "%m/%d/%Y"]:
        try:
            return datetime.datetime.strptime(text, pattern).date().isoformat()
        except ValueError:
            pass
    return text


def to_hour(value):
    """Turn an hour like 9 or '09:00' into the number 9."""
    return int(str(value).split(":")[0])


def get_current_aqi():
    """Get the latest AQI readings (PM2.5 and ozone) for our ZIP code."""
    data = get_json("/observation/current/ziplatlong/")   # a list: one item per pollutant

    result = {"date": None, "hour": None, "area": None, "pm25": None, "o3": None}
    for item in data:
        item = lower_keys(item)
        aqi = item.get("nowcastaqi")
        if aqi is None or aqi < 0:           # a negative AQI means "unavailable"
            continue
        result["date"] = to_date(item["dateobserved"])
        result["hour"] = to_hour(item["hourobserved"])
        result["area"] = item.get("reportingareaname")
        name = item.get("parametername")
        if name == "PM2.5":
            result["pm25"] = aqi
        elif name == "O3":
            result["o3"] = aqi

    # The overall AQI is the WORSE (higher) of the two pollutants
    values = [v for v in [result["pm25"], result["o3"]] if v is not None]
    if len(values) == 0:
        return None                          # no readings right now
    result["aqi"] = max(values)
    result["category"] = category_name(result["aqi"])
    return result


def get_official_forecast():
    """Get the EPA's own forecast AQI for tomorrow (our model will try to beat it)."""
    tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
    data = get_json("/forecast/current/")

    best = None
    for item in data:
        item = lower_keys(item)
        if to_date(item.get("datevalid", "")) != tomorrow:
            continue
        aqi = item.get("aqi")
        if aqi is not None and aqi >= 0:     # -1 means "no number given"
            if best is None or aqi > best:
                best = aqi
    return best


def category_name(aqi):
    """Turn an AQI number into its category name."""
    if aqi <= 50:
        return "Good"
    elif aqi <= 100:
        return "Moderate"
    elif aqi <= 150:
        return "Unhealthy for Sensitive Groups"
    elif aqi <= 200:
        return "Unhealthy"
    elif aqi <= 300:
        return "Very Unhealthy"
    else:
        return "Hazardous"


if __name__ == "__main__":
    print("RAW observation answer from AirNow:")
    print(get_json("/observation/current/ziplatlong/"))
    print()
    print("My tidy result:", get_current_aqi())
    print("Official forecast for tomorrow:", get_official_forecast())