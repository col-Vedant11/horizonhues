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
        base_date = pd.Timestamp(year=2023, month=month, day=day) # Use a consistent non-leap year
    except ValueError:
        return jsonify({"error": "Invalid date provided."}), 400

    api_url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={lat}&longitude={lon}"
        f"&start_date=2005-01-01&end_date=2024-12-31"
        f"&daily=temperature_2m_max,precipitation_sum"
    )

    try:
        response = requests.get(api_url, timeout=15)
        response.raise_for_status()
        data = response.json()
    except requests.exceptions.RequestException as e:
        return jsonify({"error": "Failed to fetch from Open-Meteo API"}), 500
    
    df = pd.DataFrame(data['daily'])
    df['time'] = pd.to_datetime(df['time'])
    df.set_index('time', inplace=True)

    # --- NEW: 7-Day Trend Calculation ---
    trend_labels = []
    trend_data = []

    for i in range(-3, 4): # Loop from 3 days before to 3 days after
        current_date = base_date + timedelta(days=i)
        target_day_of_year = current_date.dayofyear
        
        # Filter for the specific day of the year across all years
        day_df = df[df.index.dayofyear == target_day_of_year]
        avg_temp = day_df['temperature_2m_max'].mean()
        
        trend_labels.append(current_date.strftime('%b %d')) # Format label as "Oct 05"
        trend_data.append(round(avg_temp, 2) if pd.notna(avg_temp) else None)

    # --- Find stats for the single selected day ---
    daily_stats = {
        "historical_avg_max_temp": trend_data[3], # The middle value is the selected day
        "probability_of_rain": 0 # Placeholder, can be recalculated if needed
    }
    # Recalculate rain probability for the single day
    day_df_for_rain = df[df.index.dayofyear == base_date.dayofyear]
    rainy_days = (day_df_for_rain['precipitation_sum'] > 1.0).sum()
    total_days = len(day_df_for_rain)
    daily_stats["probability_of_rain"] = round(rainy_days / total_days, 2) if total_days > 0 else 0


    # --- Predictive calculation (same as before) ---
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