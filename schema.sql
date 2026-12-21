CREATE TABLE IF NOT EXISTS readings (
    id INTEGER PRIMARY KEY,
    collected_at TEXT NOT NULL, -- when our program ran
    date_observed TEXT NOT NULL, -- date of the AirNow reading
    hour_observed INTEGER NOT NULL,-- hour of the AirNow reading (0-23)
    area TEXT, -- AirNow reporting area
    aqi_pm25 INTEGER,
    aqi_o3 INTEGER,
    aqi INTEGER, -- the worse of the two
    category TEXT,
    temp_f REAL,
    wind_mph REAL,
    humidity REAL,
    official_forecast_aqi INTEGER -- EPA's forecast for tomorrow
);

CREATE INDEX IF NOT EXISTS idx_readings_date ON readings(date_observed, hour_observed);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY,
    made_on TEXT NOT NULL, -- date the prediction was made
    for_date TEXT NOT NULL, -- the day being predicted
    predicted_class TEXT NOT NULL, -- GOOD / MODERATE / SENSITIVE+
    confidence REAL,
    actual_class TEXT -- filled in after that day happens
);