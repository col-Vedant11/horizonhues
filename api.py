import requests
import pandas as pd
from flask import Flask, jsonify
from flask_cors import CORS
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app)

@app.route("/weatherdata/<float:lat>/<float:lon>/<int:year>/<int:month>/<int:day>")
def get_weather_data(lat, lon, year, month, day):
    try:
        base_date = pd.Timestamp(year=2023, month=month, day=day)
    except ValueError:
        return jsonify({"error": "Invalid date provided."}), 400

    # --- UPDATED: Requesting 10 years of data instead of 20 ---
    start_date_str = "2015-01-01"
    end_date_str = "2024-12-31"

    api_url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={lat}&longitude={lon}"
        f"&start_date={start_date_str}&end_date={end_date_str}"
        f"&daily=temperature_2m_max,precipitation_sum"
    )

    try:
        response = requests.get(api_url, timeout=120) # Keep long timeout
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.RequestException as e:
        # This will now be printed in the Render logs if it happens
        print(f"ERROR: API request failed: {e}") 
        return jsonify({"error": "Failed to fetch data from Open-Meteo API"}), 500
    
    df = pd.DataFrame(data['daily'])
    df['time'] = pd.to_datetime(df['time'])
    df.set_index('time', inplace=True)

    # --- Calculations remain the same ---
    trend_labels = []
    trend_data = []
    for i in range(-3, 4):
        current_date = base_date + timedelta(days=i)
        target_day_of_year = current_date.dayofyear
        day_df = df[df.index.dayofyear == target_day_of_year]
        avg_temp = day_df['temperature_2m_max'].mean()
        trend_labels.append(current_date.strftime('%b %d'))
        trend_data.append(round(avg_temp, 2) if pd.notna(avg_temp) else None)

    daily_stats = {
        "historical_avg_max_temp": trend_data[3],
        "probability_of_rain": 0
    }
    day_df_for_rain = df[df.index.dayofyear == base_date.dayofyear]
    rainy_days = (day_df_for_rain['precipitation_sum'] > 1.0).sum()
    total_days = len(day_df_for_rain)
    daily_stats["probability_of_rain"] = round(rainy_days / total_days, 2) if total_days > 0 else 0

    predicted_stats = {}
    base_year = 2024
    if year > base_year and daily_stats["historical_avg_max_temp"] is not None:
        num_years = year - base_year
        predicted_temp = daily_stats["historical_avg_max_temp"] * ((1 + 0.0022) ** num_years)
        temp_increase = predicted_temp - daily_stats["historical_avg_max_temp"]
        predicted_rain_prob = daily_stats["probability_of_rain"] * ((1 + 0.07) ** temp_increase)
        predicted_stats = {
            "predicted_avg_max_temp": round(predicted_temp, 2),
            "predicted_probability_of_rain": round(min(predicted_rain_prob, 1.0), 2)
        }

    final_result = {
        "daily_stats": daily_stats,
        "predicted_stats": predicted_stats,
        "weekly_trend": {
            "labels": trend_labels,
            "data": trend_data
        }
    }
    return jsonify(final_result)
