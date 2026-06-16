import asyncio
import json
import signal
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any
from typing_extensions import TypedDict

from dotenv import load_dotenv
from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam, ChatCompletionToolParam
from yaspin import yaspin

from api import get_weather, research_topic


load_dotenv()

MODEL = "gpt-4o-mini"

TOOLS: list[ChatCompletionToolParam] = [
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
            "description": "Research a topic. If the result implies it's cached, make sure to convey this in responses.",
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

ToolFunction = Callable[..., Awaitable[dict[str, Any]]]


class ToolCallEvent(TypedDict):
    type: str
    id: str
    name: str
    arguments: dict[str, Any]


TOOL_DISPATCH: dict[str, ToolFunction] = {
    "get_weather": get_weather,
    "research_topic": research_topic,
}


def tool_spinner_text(tool_name: str, arguments: dict[str, Any]) -> str:
    if tool_name == "get_weather":
        return f"Checking weather in {arguments.get('location', 'city')}..."
    if tool_name == "research_topic":
        return f"Researching {arguments.get('topic', 'topic')}..."
    return f"Running {tool_name}..."


async def call_llm(
    messages: list[ChatCompletionMessageParam],
) -> AsyncIterator[str | ToolCallEvent]:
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


async def run_turn(messages: list[ChatCompletionMessageParam], user_input: str) -> None:
    pending: list[ChatCompletionMessageParam] = [
        {"role": "user", "content": user_input}
    ]

    while True:
        text_parts: list[str] = []
        tool_calls: list[ToolCallEvent] = []

        async for event in call_llm(messages + pending):
            if isinstance(event, str):
                print(event, end="", flush=True)
                text_parts.append(event)
            else:
                tool_calls.append(event)

        if not tool_calls:
            print()
            break

        pending.append(
            {
                "role": "assistant",
                "content": "".join(text_parts) or None,
                "tool_calls": [
                    {
                        "id": tool_call["id"],
                        "type": "function",
                        "function": {
                            "name": tool_call["name"],
                            "arguments": json.dumps(tool_call["arguments"]),
                        },
                    }
                    for tool_call in tool_calls
                ],
            }
        )

        for tool_call in tool_calls:
            tool = TOOL_DISPATCH.get(tool_call["name"])
            if tool is None:
                result = {"error": f"Unknown tool: {tool_call['name']}"}
            else:
                with yaspin(
                    text=tool_spinner_text(tool_call["name"], tool_call["arguments"])
                ) as spinner:
                    result = await tool(
                        **tool_call["arguments"],
                        on_status=lambda status: setattr(spinner, "text", status),
                    )

            pending.append(
                {
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": json.dumps(result),
                }
            )

    messages.extend(pending)


async def read_user_input(prompt: str) -> str:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, input, prompt)


async def main() -> None:
    messages: list[ChatCompletionMessageParam] = []
    current_task: asyncio.Task[None] | None = None
    loop = asyncio.get_running_loop()

    def cancel_current_turn() -> None:
        if current_task is not None and not current_task.done():
            current_task.cancel()

    loop.add_signal_handler(signal.SIGINT, cancel_current_turn)

    while True:
        user_input = await read_user_input("> ")
        if user_input.strip().lower() in {"quit", "exit", "q"}:
            break

        current_task = asyncio.create_task(run_turn(messages, user_input))
        try:
            await current_task
        except asyncio.CancelledError:
            print("\n[cancelled]")
        except Exception as exc:
            print(f"\n[error: {exc}]")
        finally:
            current_task = None


if __name__ == "__main__":
    asyncio.run(main())
