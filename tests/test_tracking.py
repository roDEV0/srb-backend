"""Tests for the appear and disappear events."""
from datetime import datetime, timedelta, timezone

from models.events.session_events import AppearEvent, DisappearEvent
from tasks.relationships import RelationshipManager
from tasks.sessions import SessionManager, compare_active_sessions

UUID = "11111111-2222-3333-4444-555555555555"


async def poll(api, sessions, position=None, online=True):
    """One polling cycle. position=None means the player isn't on the map."""
    api.online = {UUID} if online else set()
    api.positions = [] if position is None else [{
        "uuid": UUID.replace("-", ""), "world": "minecraft_overworld",
        "x": position[0], "y": position[1], "z": position[2]}]
    await compare_active_sessions(api, sessions, RelationshipManager())


def age_positions(sessions, seconds=30):
    """Pretend the stored samples are older, so tests don't have to sleep."""
    old = (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat()
    for sample in sessions.active[UUID].positions:
        if "timestamp" in sample:
            sample["timestamp"] = old


async def saved(model):
    return [(e.x, e.y, e.z) for e in await model.all()]


def test_staying_visible_makes_no_events(api, run):
    async def scenario():
        api.add_player(UUID)
        sessions = SessionManager()
        await poll(api, sessions, (1, 64, 1))  # first sighting
        await poll(api, sessions, (2, 64, 2))
        assert await saved(AppearEvent) == []
        assert await saved(DisappearEvent) == []
        assert len(sessions.active[UUID].positions) == 2
    run(scenario)


def test_disappear_then_reappear(api, run):
    async def scenario():
        api.add_player(UUID)
        sessions = SessionManager()
        await poll(api, sessions, (1, 64, 1))
        age_positions(sessions)
        await poll(api, sessions)  # goes underground
        await poll(api, sessions)  # still underground
        assert await saved(DisappearEvent) == [(1, 64, 1)]  # once, last seen
        await poll(api, sessions, (9, 70, 9))
        assert await saved(AppearEvent) == [(9, 70, 9)]
    run(scenario)


def test_hidden_since_login_makes_no_events(api, run):
    async def scenario():
        api.add_player(UUID)
        sessions = SessionManager()
        await poll(api, sessions)
        assert await saved(AppearEvent) == []
        assert await saved(DisappearEvent) == []
    run(scenario)


def test_logging_off_is_not_disappearing(api, run):
    async def scenario():
        api.add_player(UUID)
        sessions = SessionManager()
        await poll(api, sessions, (1, 64, 1))
        await poll(api, sessions, online=False)
        assert await saved(DisappearEvent) == []
    run(scenario)
