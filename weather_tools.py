"""Weather tools the agent can call.

Primary source: OpenWeatherMap (needs OPENWEATHER_API_KEY).
Fallback: wttr.in, a free no-key weather service, so the project still
runs without a weather key. The LLM never sees the difference; each tool
returns a compact JSON string either way.

UV index: wttr.in always provides it. With OpenWeatherMap it comes from
the One Call API 3.0, which needs the free "One Call by Call" subscription
on the OpenWeatherMap account; if that call fails, UV is quietly omitted
and everything else still works.
"""

import json
import os
from typing import Any, Optional

import requests

OPENWEATHER_BASE = "https://api.openweathermap.org"
WTTR_BASE = "https://wttr.in"
TIMEOUT = 15

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_current_weather",
            "description": "Get the current weather for a city.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "City name, e.g. 'Cairo' or 'London, UK'.",
                    },
                    "units": {
                        "type": "string",
                        "enum": ["metric", "imperial"],
                        "description": "metric = Celsius, imperial = Fahrenheit.",
                    },
                },
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather_forecast",
            "description": "Get the weather forecast for a city for the next 1-3 days.",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "City name, e.g. 'Cairo' or 'London, UK'.",
                    },
                    "days": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 3,
                        "description": "Number of days ahead (1-3).",
                    },
                    "units": {
                        "type": "string",
                        "enum": ["metric", "imperial"],
                        "description": "metric = Celsius, imperial = Fahrenheit.",
                    },
                },
                "required": ["city"],
            },
        },
    },
]


def call_tool(name: str, args: dict[str, Any]) -> str:
    """Dispatch a tool call from the LLM and return a JSON string result."""
    try:
        if name == "get_current_weather":
            return get_current_weather(**args)
        if name == "get_weather_forecast":
            return get_weather_forecast(**args)
        return json.dumps({"error": f"unknown tool: {name}"})
    except requests.RequestException as exc:
        return json.dumps({"error": f"weather request failed: {exc}"})
    except Exception as exc:  # bad args from the model, API errors, etc.
        return json.dumps({"error": str(exc)})


def _onecall_uv(
    lat: float, lon: float, api_key: str, days: int = 0
) -> Optional[dict[str, Any]]:
    """UV index from OpenWeatherMap One Call API 3.0.

    Returns {'current': uvi, 'daily': [uvi, ...]} or None when the account
    has no One Call subscription or the call fails. Never raises.
    """
    try:
        resp = requests.get(
            f"{OPENWEATHER_BASE}/data/3.0/onecall",
            params={
                "lat": lat,
                "lon": lon,
                "appid": api_key,
                "exclude": "minutely,hourly,alerts",
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError):
        return None

    out: dict[str, Any] = {}
    current = data.get("current", {})
    if "uvi" in current:
        out["current"] = current["uvi"]
    if days and data.get("daily"):
        out["daily"] = [day.get("uvi") for day in data["daily"][:days]]
    return out or None


def get_current_weather(city: str, units: str = "metric") -> str:
    """Current conditions for a city, as a compact JSON string."""
    api_key = os.getenv("OPENWEATHER_API_KEY")
    if api_key:
        resp = requests.get(
            f"{OPENWEATHER_BASE}/data/2.5/weather",
            params={"q": city, "appid": api_key, "units": units},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        payload = {
            "source": "openweathermap",
            "city": data["name"],
            "country": data["sys"]["country"],
            "temperature": data["main"]["temp"],
            "feels_like": data["main"]["feels_like"],
            "humidity_pct": data["main"]["humidity"],
            "wind_speed": data["wind"]["speed"],
            "conditions": data["weather"][0]["description"],
            "units": units,
        }
        uv = _onecall_uv(data["coord"]["lat"], data["coord"]["lon"], api_key)
        if uv and "current" in uv:
            payload["uv_index"] = uv["current"]
        return json.dumps(payload)

    # No-key fallback: wttr.in JSON API.
    resp = requests.get(
        f"{WTTR_BASE}/{city}",
        params={"format": "j1"},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    current = resp.json()["current_condition"][0]
    celsius = units != "imperial"
    return json.dumps(
        {
            "source": "wttr.in",
            "city": city,
            "temperature": float(current["temp_C" if celsius else "temp_F"]),
            "feels_like": float(current["FeelsLikeC" if celsius else "FeelsLikeF"]),
            "humidity_pct": float(current["humidity"]),
            "uv_index": float(current["uvIndex"]),
            "wind_speed": float(current["windspeedKmph"]),
            "conditions": current["weatherDesc"][0]["value"],
            "units": units,
        }
    )


def get_weather_forecast(city: str, days: int = 1, units: str = "metric") -> str:
    """Daily forecast for the next `days` days (1-3), as a JSON string."""
    days = max(1, min(int(days), 3))
    api_key = os.getenv("OPENWEATHER_API_KEY")
    if api_key:
        resp = requests.get(
            f"{OPENWEATHER_BASE}/data/2.5/forecast",
            params={"q": city, "appid": api_key, "units": units},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        # OpenWeatherMap returns 3-hour steps; keep one entry per day (midday).
        daily: dict[str, dict[str, Any]] = {}
        for item in data["list"]:
            date = item["dt_txt"].split(" ")[0]
            if date not in daily or "12:00" in item["dt_txt"]:
                daily[date] = {
                    "date": date,
                    "temp": item["main"]["temp"],
                    "temp_min": item["main"]["temp_min"],
                    "temp_max": item["main"]["temp_max"],
                    "humidity_pct": item["main"]["humidity"],
                    "conditions": item["weather"][0]["description"],
                }
        entries = list(daily.values())[:days]
        uv = _onecall_uv(
            data["city"]["coord"]["lat"],
            data["city"]["coord"]["lon"],
            api_key,
            days=days,
        )
        if uv and "daily" in uv:
            # One Call daily[0] is today, same order as the forecast list.
            for entry, uvi in zip(entries, uv["daily"]):
                if uvi is not None:
                    entry["uv_index"] = uvi
        return json.dumps(
            {
                "source": "openweathermap",
                "city": data["city"]["name"],
                "country": data["city"]["country"],
                "forecast": entries,
                "units": units,
            }
        )

    resp = requests.get(
        f"{WTTR_BASE}/{city}",
        params={"format": "j1"},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    forecast = []
    for day in resp.json()["weather"][:days]:
        midday = day["hourly"][4]  # ~midday entry
        forecast.append(
            {
                "date": day["date"],
                "temp_min": float(
                    day["mintempC" if units != "imperial" else "mintempF"]
                ),
                "temp_max": float(
                    day["maxtempC" if units != "imperial" else "maxtempF"]
                ),
                "humidity_pct": float(midday["humidity"]),
                "uv_index": float(midday["uvIndex"]),
                "conditions": midday["weatherDesc"][0]["value"],
            }
        )
    return json.dumps(
        {
            "source": "wttr.in",
            "city": city,
            "forecast": forecast,
            "units": units,
        }
    )
