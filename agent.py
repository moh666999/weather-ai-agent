"""Weather AI agent.

Takes a natural-language weather question, lets an LLM decide which
weather tool to call (function calling), and answers in plain language.

Usage:
    python agent.py "how hot is Cairo today?"
    python agent.py            # interactive mode
"""

import json
import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

from weather_tools import TOOL_SCHEMAS, call_tool

load_dotenv()

SYSTEM_PROMPT = (
    "You are a friendly weather assistant. "
    "Answer weather questions by calling the provided tools. "
    "Default to Celsius unless the user asks otherwise. "
    "Keep answers short, conversational, and include the actual numbers "
    "the tools returned. If a city is ambiguous, pick the best-known one "
    "and mention your choice."
)

MAX_TOOL_ROUNDS = 6


def run_agent(question: str) -> str:
    """Run one question through the LLM + tool-calling loop."""
    client = OpenAI()  # reads OPENAI_API_KEY from the environment
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    for _ in range(MAX_TOOL_ROUNDS):
        response = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            messages=messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
        )
        message = response.choices[0].message
        messages.append(message)

        if not message.tool_calls:
            return message.content or "(no answer)"

        for tool_call in message.tool_calls:
            try:
                args = json.loads(tool_call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = call_tool(tool_call.function.name, args)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result,
                }
            )

    return "Sorry, I got stuck checking the weather. Try rephrasing the question."


def main() -> None:
    if not os.getenv("OPENAI_API_KEY"):
        sys.exit(
            "OPENAI_API_KEY is not set. Copy .env.example to .env and add your key."
        )

    if len(sys.argv) > 1:
        print(run_agent(" ".join(sys.argv[1:])))
        return

    print("Weather AI agent (Ctrl+C to quit)")
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break
        if question:
            print(f"Agent: {run_agent(question)}")


if __name__ == "__main__":
    main()
