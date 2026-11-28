# Weather AI Agent

A small, real AI agent that answers natural-language weather questions. Ask it
"how hot is Cairo today?" or "will it rain in Alexandria this weekend?" and it
decides what to fetch, calls a weather API, and replies in plain language.

## Architecture in 3 lines

1. Your question goes to an LLM (OpenAI) together with two tool definitions:
   `get_current_weather` and `get_weather_forecast`.
2. The model picks a tool and arguments; `weather_tools.py` executes the call
   against OpenWeatherMap, or against the free no-key wttr.in service as a
   fallback, and hands the JSON back to the model.
3. The model writes the final answer. That's the whole agent loop, in
   `agent.py:run_agent()`.

## Setup

```bash
git clone <this-repo>
cd weather-ai-agent
python -m venv .venv && source .venv/bin/activate   # optional but recommended
pip install -r requirements.txt
cp .env.example .env
# edit .env and add your keys
```

## API keys

| Key | Required? | Where to get it |
| --- | --- | --- |
| `OPENAI_API_KEY` | Yes, this is the agent's brain | https://platform.openai.com/api-keys |
| `OPENWEATHER_API_KEY` | No | Free key at https://home.openweathermap.org/api_keys |

Every answer includes humidity and UV index. One note on UV: with
OpenWeatherMap it comes from the One Call API 3.0, which asks you to
activate the free "One Call by Call" subscription on your OpenWeatherMap
account. If that is not active, UV is quietly left out of the
OpenWeatherMap answers and everything else works. The zero-key wttr.in
fallback always includes UV, no setup needed.

Without `OPENWEATHER_API_KEY` the agent still works: weather data comes from
[wttr.in](https://wttr.in), which needs no key. The OpenWeatherMap path is the
primary one once you add the key.

Keys are read from environment variables (via `.env`). `.env` is gitignored;
only `.env.example` is committed. Never commit real keys.

## Run it

```bash
# One question:
python agent.py "how hot is Cairo today?"

# Interactive chat:
python agent.py
```

Example output:

```
$ python agent.py "how hot is Cairo today?"
Right now in Cairo it's about 31C (feels like 33C) with clear skies,
humidity around 40%, and a UV index of 8, so sunscreen is a good idea.

$ python agent.py "should I take an umbrella to London tomorrow?"
Yes, worth taking one. Tomorrow in London expect light rain, highs near
14C, and humidity around 85%.
```

## Files

- `agent.py` - the agent loop (LLM + function calling), CLI entry point.
- `weather_tools.py` - the two tools the agent can call, with the
  OpenWeatherMap primary path and the wttr.in fallback.
- `requirements.txt`, `.env.example`, `.gitignore`.

---

ملاحظة سريعة بالعربي: المشروع ده Agent بيسأله عن حالة الجو بالطبيعي، وهو بيقرر
ينده على أنهي API، يجيب البيانات، ويرد عليك بإجابة مفهومة. شغال حتى من غير مفتاح
طقس (بيستخدم wttr.in)، بس محتاج مفتاح OpenAI في ملف `.env`.
