import asyncio
import os
from collections.abc import Callable
from typing import Any

import httpx
from dotenv import load_dotenv


load_dotenv()

TIMEOUT = 20.0
MAX_ATTEMPTS = 3
MAX_TOTAL_WAIT = 30.0
BASE_URL = os.getenv(
    "BASE",
    "https://elyos-interview-907656039105.europe-west2.run.app",
)
API_KEY = os.getenv("ELYOS_API_KEY")
HEADERS: dict[str, str] | None = {"X-API-Key": API_KEY} if API_KEY else None


async def _get_json(
    path: str,
    params: dict[str, str],
    on_status: Callable[[str], None] = print,
) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            total_wait = 0.0

            for attempt in range(MAX_ATTEMPTS):
                response = await client.get(
                    f"{BASE_URL}{path}",
                    params=params,
                    headers=HEADERS,
                )
                data = response.json()

                if not isinstance(data, dict) or not data:
                    if attempt == MAX_ATTEMPTS - 1:
                        return {"error": "no result returned"}

                    try:
                        on_status("no result returned, retrying")
                    except Exception:
                        pass

                    continue

                if data.get("status") != "throttled":
                    return data

                if attempt == MAX_ATTEMPTS - 1:
                    return {"error": "rate limited after 3 attempts"}

                retry_after = float(data.get("retry_after_seconds", 0))
                if total_wait + retry_after > MAX_TOTAL_WAIT:
                    return {"error": "rate limited, gave up"}

                try:
                    on_status(f"rate limited, waiting {retry_after}s")
                except Exception:
                    pass

                await asyncio.sleep(retry_after)
                total_wait += retry_after

            return {"error": "rate limited after 3 attempts"}
    except httpx.TimeoutException:
        return {"error": "Request timed out"}
    except httpx.RequestError as exc:
        return {"error": f"Request failed: {exc.__class__.__name__}"}
    except ValueError:
        return {"error": "Response was not valid JSON"}


async def get_weather(
    location: str,
    on_status: Callable[[str], None] = print,
) -> dict[str, Any]:
    return await _get_json("/weather", {"location": location}, on_status)


async def research_topic(
    topic: str,
    on_status: Callable[[str], None] = print,
) -> dict[str, Any]:
    return await _get_json("/research", {"topic": topic}, on_status)


async def main() -> None:
    weather = await get_weather("London")
    research = await research_topic("artificial intelligence")

    print(weather)
    print(research)


if __name__ == "__main__":
    asyncio.run(main())
