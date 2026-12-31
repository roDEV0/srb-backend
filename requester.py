import aiohttp
import os

BASE_URL = "https://api.earthmc.net/v4/"
HEADER = {
    "Authorization": f"Bearer {os.getenv("API_KEY", "")}"
}

async def post_request(session: aiohttp.ClientSession, category: str, data: list[str]):
    async with session.post(f"{BASE_URL}{category}", json={"query": data}, headers=HEADER) as response:
        return await response.json() if response.status == 200 else []

async def get_request(session: aiohttp.ClientSession, category: str):
    async with session.get(f"{BASE_URL}{category}", headers=HEADER) as response:
        return await response.json() if response.status == 200 else []

async def position_request(session: aiohttp.ClientSession):
    async with session.get('https://map.earthmc.net/tiles/players.json', headers=None) as response:
        return await response.json() if response.status == 200 else []
