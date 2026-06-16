import asyncio
import os
from typing import Any

import httpx
from dotenv import load_dotenv


load_dotenv()

TIMEOUT = 20.0
MAX_ATTEMPTS = 3
BASE_URL = os.getenv(
    "BASE",
    "https://elyos-interview-907656039105.europe-west2.run.app",
)
API_KEY = os.getenv("ELYOS_API_KEY")


async def _get_json(path: str, params: dict[str, str]) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            for attempt in range(MAX_ATTEMPTS):
                response = await client.get(
                    f"{BASE_URL}{path}",
                    params=params,
                    headers={"X-API-Key": API_KEY},
                )
                data = response.json()

                if data.get("status") != "throttled":
                    return data

                if attempt == MAX_ATTEMPTS - 1:
                    return {"error": "rate limited after 3 attempts"}

                await asyncio.sleep(data.get("retry_after_seconds", 0))

            return {"error": "rate limited after 3 attempts"}
    except httpx.TimeoutException:
        return {"error": "Request timed out"}
    except httpx.RequestError as exc:
        return {"error": f"Request failed: {exc.__class__.__name__}"}
    except ValueError:
        return {"error": "Response was not valid JSON"}


async def get_weather(location: str) -> dict[str, Any]:
    return await _get_json("/weather", {"location": location})


async def research_topic(topic: str) -> dict[str, Any]:
    return await _get_json("/research", {"topic": topic})


async def main() -> None:
    weather = await get_weather("London")
    research = await research_topic("artificial intelligence")

    print(weather)
    print(research)


if __name__ == "__main__":
    asyncio.run(main())
