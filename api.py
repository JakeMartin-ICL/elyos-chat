import asyncio
import os

import httpx
from dotenv import load_dotenv


load_dotenv()

BASE_URL = os.getenv(
    "BASE",
    "https://elyos-interview-907656039105.europe-west2.run.app",
)
API_KEY = os.getenv("ELYOS_API_KEY")


async def get_weather(location):
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/weather",
            params={"location": location},
            headers={"X-API-Key": API_KEY},
        )
        return response.json()


async def research_topic(topic):
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{BASE_URL}/research",
            params={"topic": topic},
            headers={"X-API-Key": API_KEY},
        )
        return response.json()


async def main():
    weather = await get_weather("London")
    research = await research_topic("artificial intelligence")

    print(weather)
    print(research)


if __name__ == "__main__":
    asyncio.run(main())
