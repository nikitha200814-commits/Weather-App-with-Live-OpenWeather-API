# Weather-App-with-Live-OpenWeather-API
# Weather App

A small Python app that shows current weather and a 5-day forecast for any city,
using the OpenWeatherMap REST API. It has a Tkinter window and a command-line mode.

## Features
- Temperature (Celsius), humidity, and weather description
- 5-day forecast (daily min/max, average humidity, most common conditions)
- Handles unknown cities, bad/missing API key, rate limits, timeouts, and network errors
- Caches results for 10 minutes to stay within the free request limit
- API key kept in `.env`, never in the code or repository

## Setup

1. **Install Python 3.9+** (Tkinter ships with the standard Windows/macOS installers).
2. **Install dependencies**
   ```
   pip install -r requirements.txt
   ```
3. **Get an API key**
   - Create a free account at https://openweathermap.org
   - Open your profile, then "My API keys", and copy the key
   - New keys can take from a few minutes up to a couple of hours to activate.
     If you get a 401 error, wait and try again.
4. **Add the key**
   ```
   cp .env.example .env
   ```
   Then edit `.env` and replace `your_api_key_here` with your key:
   ```
   OPENWEATHER_API_KEY=abc123...
   ```

## Usage

GUI:
```
python weather_app.py
```
Type a city and press Enter.

CLI (one or more cities):
```
python weather_app.py London
python weather_app.py Paris Tokyo Chennai
```

## Protecting the API key
The key lives only in `.env`, which is listed in `.gitignore` so it is never committed.
The code reads it with `python-dotenv`. Only `.env.example` (with a placeholder) is in the repo.
Error messages never print the request URL. If a key ever leaks, delete it in your
OpenWeatherMap account and create a new one.

## Tested cities
London, Chennai, Tokyo, New York, Sydney (plus an invalid name to check error handling).
