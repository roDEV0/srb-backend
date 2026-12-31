"""Offline test harness: fake EarthMC API + throwaway in-memory database."""
import asyncio
import json

import pytest
from httpx_sse import ServerSentEvent
from tortoise import Tortoise

from settings import TORTOISE_ORM


class FakeResponse:
    def __init__(self, payload):
        self.status, self.payload = 200, payload

    async def json(self):
        return self.payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class FakeEarthMC:
    """Stands in for aiohttp.ClientSession. Edit its dicts to set up any scenario."""

    def __init__(self):
        self.players, self.towns, self.nations = {}, {}, {}
        self.online, self.positions = set(), []
        self.sent_headers = []  # (url, headers) for every request

    def add_player(self, uuid, name="Steve", last_online_days=0, town=None,
                   nation=None, mayor=False, king=False, balance=0):
        import time
        now = int(time.time() * 1000)
        self.players[uuid] = {
            "uuid": uuid, "name": name,
            "timestamps": {"registered": now - 10**10,
                           "lastOnline": now - last_online_days * 86_400_000},
            "stats": {"balance": balance},
            "town": {"uuid": town}, "nation": {"uuid": nation},
            "status": {"isMayor": mayor, "isKing": king},
        }

    def add_town(self, uuid, name="Town"):
        self.towns[uuid] = {"uuid": uuid, "name": name,
                            "timestamps": {"registered": 0},
                            "stats": {"balance": 0},
                            "coordinates": {"townBlocks": [[0, 0]]}}

    def add_nation(self, uuid, name="Nation"):
        self.nations[uuid] = {"uuid": uuid, "name": name,
                              "timestamps": {"registered": 0},
                              "stats": {"balance": 0}}

    def post(self, url, json, headers=None):
        self.sent_headers.append((url, headers))
        table = getattr(self, url.rstrip("/").split("/")[-1])
        return FakeResponse([table[u] for u in json["query"] if u in table])

    def get(self, url, headers=None):
        self.sent_headers.append((url, headers))
        if url.endswith("players.json"):
            return FakeResponse({"players": self.positions})
        return FakeResponse({"players": [{"uuid": u} for u in self.online]})


def event(name, data):
    return ServerSentEvent(event=name, data=json.dumps(data))


@pytest.fixture
def api():
    return FakeEarthMC()


@pytest.fixture
def run():
    """Run a test coroutine against a fresh database."""
    def _run(coro_fn):
        async def wrapper():
            config = {**TORTOISE_ORM, "connections": {"default": "sqlite://:memory:"}}
            await Tortoise.init(config)
            await Tortoise.generate_schemas()
            try:
                await coro_fn()
            finally:
                await Tortoise.close_connections()
        asyncio.run(wrapper())
    return _run
