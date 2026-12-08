"""Weather app: current conditions + 5-day forecast from OpenWeatherMap.

Usage:
    python weather_app.py              # opens the Tkinter window
    python weather_app.py London       # CLI mode for one city
    python weather_app.py Paris Tokyo  # CLI mode for several cities
"""

import os
import sys
import time
import threading
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

import requests
from dotenv import load_dotenv

load_dotenv()  # reads OPENWEATHER_API_KEY from .env (which is git-ignored)

BASE_URL = "https://api.openweathermap.org/data/2.5"
TIMEOUT_SECONDS = 10
CACHE_TTL_SECONDS = 600  # 10 minutes: avoids burning the free request limit
_cache = {}  # {(endpoint, city): (timestamp, json)}


class WeatherError(Exception):
    """Any problem we want to show to the user as a friendly message."""


# --------------------------------------------------------------------------
# API layer
# --------------------------------------------------------------------------
def get_api_key():
    key = os.getenv("OPENWEATHER_API_KEY", "").strip()
    if not key or key == "your_api_key_here":
        raise WeatherError(
            "No API key found. Copy .env.example to .env and put your "
            "OpenWeatherMap key in it (see README)."
        )
    return key


def _fetch(endpoint, city):
    """GET one endpoint with caching and full error handling. Returns parsed JSON."""
    city = city.strip()
    if not city:
        raise WeatherError("Please enter a city name.")

    cache_key = (endpoint, city.lower())
    hit = _cache.get(cache_key)
    if hit and time.time() - hit[0] < CACHE_TTL_SECONDS:
        return hit[1]

    params = {"q": city, "appid": get_api_key(), "units": "metric"}
    try:
        response = requests.get(f"{BASE_URL}/{endpoint}", params=params, timeout=TIMEOUT_SECONDS)
    except requests.exceptions.Timeout:
        raise WeatherError("The request timed out. Try again in a moment.") from None
    except requests.exceptions.ConnectionError:
        raise WeatherError("Network error. Check your internet connection.") from None
    except requests.exceptions.RequestException:
        # Deliberately not printing the exception: its text can include the URL (and key).
        raise WeatherError("Something went wrong while contacting the weather service.") from None

    if response.status_code == 404:
        raise WeatherError(f"City '{city}' was not found. Check the spelling.")
    if response.status_code == 401:
        raise WeatherError(
            "The API key was rejected (401). New keys can take a while to "
            "activate, so wait a bit and try again, or check the key in .env."
        )
    if response.status_code == 429:
        raise WeatherError("Too many requests (free limit reached). Wait a minute and retry.")
    if response.status_code != 200:
        raise WeatherError(f"Weather service error (HTTP {response.status_code}).")

    try:
        data = response.json()
    except ValueError:
        raise WeatherError("The weather service sent an unreadable response.") from None

    _cache[cache_key] = (time.time(), data)
    return data


def get_current(city):
    data = _fetch("weather", city)
    try:
        return {
            "city": data["name"],
            "country": data["sys"].get("country", ""),
            "temp": data["main"]["temp"],
            "feels_like": data["main"]["feels_like"],
            "humidity": data["main"]["humidity"],
            "description": data["weather"][0]["description"].capitalize(),
            "wind": data.get("wind", {}).get("speed", 0),
        }
    except (KeyError, IndexError, TypeError):
        raise WeatherError("Unexpected data format from the weather service.") from None


def get_forecast(city, max_days=5):
    """Collapse the 3-hourly forecast into one summary per day."""
    data = _fetch("forecast", city)
    try:
        offset = timedelta(seconds=data["city"].get("timezone", 0))
        days = defaultdict(lambda: {"temps": [], "descs": [], "humid": []})
        for item in data["list"]:
            local = datetime.fromtimestamp(item["dt"], tz=timezone.utc) + offset
            bucket = days[local.date()]
            bucket["temps"].append(item["main"]["temp"])
            bucket["humid"].append(item["main"]["humidity"])
            bucket["descs"].append(item["weather"][0]["description"])
    except (KeyError, IndexError, TypeError):
        raise WeatherError("Unexpected data format from the weather service.") from None

    result = []
    for date in sorted(days)[:max_days]:
        b = days[date]
        result.append({
            "date": date,
            "min": min(b["temps"]),
            "max": max(b["temps"]),
            "humidity": round(sum(b["humid"]) / len(b["humid"])),
            "description": Counter(b["descs"]).most_common(1)[0][0].capitalize(),
        })
    return result


# --------------------------------------------------------------------------
# CLI display
# --------------------------------------------------------------------------
def format_report(current, forecast):
    place = f"{current['city']}, {current['country']}".rstrip(", ")
    lines = [
        "=" * 46,
        f" {place}",
        "=" * 46,
        f" Temperature : {current['temp']:.1f} C (feels like {current['feels_like']:.1f} C)",
        f" Humidity    : {current['humidity']}%",
        f" Conditions  : {current['description']}",
        f" Wind        : {current['wind']} m/s",
        "-" * 46,
        " Forecast",
    ]
    for d in forecast:
        lines.append(
            f"  {d['date'].strftime('%a %d %b')}  {d['min']:5.1f} to {d['max']:5.1f} C  "
            f"{d['humidity']:>3}%  {d['description']}"
        )
    return "\n".join(lines)


def run_cli(cities):
    exit_code = 0
    for city in cities:
        try:
            print(format_report(get_current(city), get_forecast(city)))
        except WeatherError as err:
            print(f"[{city}] Error: {err}")
            exit_code = 1
        print()
    return exit_code


# --------------------------------------------------------------------------
# Tkinter GUI
# --------------------------------------------------------------------------
def run_gui():
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Weather App")
    root.geometry("560x470")
    root.minsize(520, 440)

    frame = ttk.Frame(root, padding=14)
    frame.pack(fill="both", expand=True)

    # Search row
    row = ttk.Frame(frame)
    row.pack(fill="x")
    city_var = tk.StringVar()
    entry = ttk.Entry(row, textvariable=city_var, font=("Segoe UI", 12))
    entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
    entry.focus()
    button = ttk.Button(row, text="Get weather")
    button.pack(side="left")

    status_var = tk.StringVar(value="Enter a city and press Enter.")
    ttk.Label(frame, textvariable=status_var, foreground="#b00020").pack(anchor="w", pady=(8, 0))

    # Current conditions
    title_var = tk.StringVar()
    temp_var = tk.StringVar()
    detail_var = tk.StringVar()
    ttk.Label(frame, textvariable=title_var, font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(10, 0))
    ttk.Label(frame, textvariable=temp_var, font=("Segoe UI", 28)).pack(anchor="w")
    ttk.Label(frame, textvariable=detail_var, font=("Segoe UI", 11)).pack(anchor="w", pady=(0, 10))

    # Forecast table
    cols = ("day", "range", "humidity", "desc")
    tree = ttk.Treeview(frame, columns=cols, show="headings", height=5)
    for col, text, width in (
        ("day", "Day", 100), ("range", "Min / Max (C)", 120),
        ("humidity", "Humidity", 80), ("desc", "Conditions", 200),
    ):
        tree.heading(col, text=text)
        tree.column(col, width=width, anchor="w")
    tree.pack(fill="both", expand=True)

    def show_error(message):
        status_var.set(message)
        button.state(["!disabled"])

    def show_result(current, forecast):
        status_var.set("")
        place = f"{current['city']}, {current['country']}".rstrip(", ")
        title_var.set(place)
        temp_var.set(f"{current['temp']:.1f} C")
        detail_var.set(
            f"{current['description']}  |  Humidity {current['humidity']}%  |  "
            f"Feels like {current['feels_like']:.1f} C"
        )
        tree.delete(*tree.get_children())
        for d in forecast:
            tree.insert("", "end", values=(
                d["date"].strftime("%a %d %b"),
                f"{d['min']:.1f} / {d['max']:.1f}",
                f"{d['humidity']}%",
                d["description"],
            ))
        button.state(["!disabled"])

    def worker(city):
        # Network calls run off the main thread so the window never freezes.
        try:
            current, forecast = get_current(city), get_forecast(city)
        except WeatherError as err:
            root.after(0, show_error, str(err))
        except Exception:
            root.after(0, show_error, "Unexpected error. Please try again.")
        else:
            root.after(0, show_result, current, forecast)

    def search(_event=None):
        city = city_var.get().strip()
        if not city:
            status_var.set("Please enter a city name.")
            return
        status_var.set("Loading...")
        button.state(["disabled"])
        threading.Thread(target=worker, args=(city,), daemon=True).start()

    button.config(command=search)
    entry.bind("<Return>", search)
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(run_cli(sys.argv[1:]))
    run_gui()
