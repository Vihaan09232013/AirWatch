# weather.py - asks the National Weather Service for the latest weather

import requests
from config import USER_AGENT, LATITUDE, LONGITUDE

HEADERS = {"User-Agent": USER_AGENT}


def get_json(url):
    """Ask the National Weather Service for data and return the JSON answer."""
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.json()


def get_weather(lat, lon):
    """Get temperature (F), wind speed (mph) and humidity (%) near a location."""
    # Step 1: ask NWS which weather stations are near this location
    point = get_json(f"https://api.weather.gov/points/{lat},{lon}")
    stations = get_json(point["properties"]["observationStations"])["features"]

    # Step 2: try the 5 nearest stations, closest first.
    # Some stations send reports with blank numbers, so we skip those.
    for station in stations[:5]:
        station_id = station["properties"]["stationIdentifier"]
        p = get_json(f"https://api.weather.gov/stations/{station_id}/observations/latest")["properties"]

        temp_c = p["temperature"]["value"] # NWS uses Celsius
        wind_kmh = p["windSpeed"]["value"] # and kilometres per hour
        humidity = p["relativeHumidity"]["value"]

        if temp_c is None:
            continue # blank report: try the next station

        return {
            "station": station_id,
            "temp_f": round(temp_c * 9 / 5 + 32, 1),
            "wind_mph": None if wind_kmh is None else round(wind_kmh * 0.621371, 1),
            "humidity": None if humidity is None else round(humidity, 1),
        }

    # None of the 5 stations had numbers right now
    return {"station": None, "temp_f": None, "wind_mph": None, "humidity": None}


if __name__ == "__main__":
    print(get_weather(LATITUDE, LONGITUDE))