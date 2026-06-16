import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

from dotenv import load_dotenv
from openai import AsyncOpenAI


load_dotenv()

MODEL = "gpt-4o-mini"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": (
                "Get the current weather for a city. Pass a plain city name only, "
                "with no country, region, commas, or extra location qualifiers."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {
                        "type": "string",
                        "description": "Plain city name only, for example London or Paris.",
                    }
                },
                "required": ["location"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "research_topic",
            "description": "Research a topic. This tool takes several seconds to return.",
            "parameters": {
                "type": "object",
                "properties": {
                    "topic": {
                        "type": "string",
                        "description": "The topic to research.",
                    }
                },
                "required": ["topic"],
                "additionalProperties": False,
            },
        },
    },
]

client = AsyncOpenAI()


async def call_llm(messages: list[dict[str, Any]]) -> AsyncIterator[str | dict[str, Any]]:
    stream = await client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=TOOLS,
        stream=True,
    )
    tool_calls: dict[int, dict[str, str]] = {}

    async for chunk in stream:
        delta = chunk.choices[0].delta
        # Text
        if delta.content:
            yield delta.content

        # Tool call(s) (need to accumulate them by index, since they can be split across multiple chunks)
        for tool_call_delta in delta.tool_calls or []:
            index = tool_call_delta.index
            tool_call = tool_calls.setdefault(
                index,
                {"id": "", "name": "", "arguments": ""},
            )

            if tool_call_delta.id:
                tool_call["id"] += tool_call_delta.id
            if tool_call_delta.function:
                if tool_call_delta.function.name:
                    tool_call["name"] += tool_call_delta.function.name
                if tool_call_delta.function.arguments:
                    tool_call["arguments"] += tool_call_delta.function.arguments

    for tool_call in tool_calls.values():
        yield {
            "type": "tool_call",
            "id": tool_call["id"],
            "name": tool_call["name"],
            "arguments": json.loads(tool_call["arguments"] or "{}"),
        }


async def main() -> None:
    messages = [
        {
            "role": "user",
            "content": "What's the weather in London?",
        }
    ]

    async for chunk in call_llm(messages):
        if isinstance(chunk, str):
            print(chunk, end="", flush=True)
        else:
            print(chunk, flush=True)
    print()


if __name__ == "__main__":
    asyncio.run(main())
