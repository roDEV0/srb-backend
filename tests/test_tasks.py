"""Tests for the polling tasks: sessions, relationships, queues and requests."""
import pytest
from tortoise import Tortoise

from models.base import Nation, Player, Town
from models.relationships.player_relationships import (PlayerNationRelationship,
    PlayerTownRelationship)
from models.relationships.relationship import PlayerRelationship
from models.session import ActiveSession, Session
from requester import HEADER, get_request, position_request, post_request
from tasks.relationships import (RelationshipManager, check_nation,
    check_relationships, check_towns, recency_checks)
from tasks.sessions import SessionManager, compare_active_sessions, format_uuid
from tasks.validity import refresh_queue
from tests.conftest import FakeResponse

UUID = "11111111-2222-3333-4444-555555555555"


async def poll(api, sessions, online):
    api.online = set(online)
    await compare_active_sessions(api, sessions, RelationshipManager())


def test_login_starts_session(api, run):
    async def scenario():
        api.add_player(UUID)
        sessions = SessionManager()
        await poll(api, sessions, [UUID])
        assert UUID in sessions.active
        assert await ActiveSession.filter(uuid=UUID).count() == 1
    run(scenario)


def test_logout_saves_session_and_positions(api, run):
    async def scenario():
        api.add_player(UUID)  # not in the database yet
        api.positions = [{"uuid": UUID.replace("-", ""), "x": 1, "y": 2, "z": 3,
                          "world": "minecraft_overworld"}]
        sessions = SessionManager()
        await poll(api, sessions, [UUID])
        await poll(api, sessions, [])
        saved = await Session.get()
        assert [p["coordinates"] for p in saved.positions] == [{"x": 1, "y": 2, "z": 3}]
        assert saved.end_time >= saved.start_time
        assert await Player.filter(uuid=UUID).count() == 1
        assert UUID not in sessions.active
    run(scenario)


def test_logout_clears_active_session(api, run):
    async def scenario():
        api.add_player(UUID)
        sessions = SessionManager()
        await poll(api, sessions, [UUID])
        await poll(api, sessions, [])
        assert await ActiveSession.all().count() == 0
    run(scenario)


def test_restart_resumes_session(api, run):
    async def scenario():
        api.add_player(UUID)
        await poll(api, SessionManager(), [UUID])
        first = (await ActiveSession.get()).start_time
        restarted = SessionManager()
        await poll(api, restarted, [UUID])
        assert restarted.active[UUID].start_time == first
    run(scenario)


def test_towns_and_nations_are_added_and_updated(api, run):
    async def scenario():
        api.add_town("t1", name="First")
        api.add_nation("n1", name="First")
        api.add_player("p1", town="t1", nation="n1")
        for name in ("First", "Second"):
            api.towns["t1"]["name"] = api.nations["n1"]["name"] = name
            await check_towns(api, ["p1"])
            await check_nation(api, ["p1"])
            assert [t.name for t in await Town.all()] == [name]
            assert [n.name for n in await Nation.all()] == [name]
    run(scenario)


async def make_world(api, **player):
    # generate_schemas skips the models' conditional unique constraints, so add them
    db = Tortoise.get_connection("default")
    for kind in ("town", "nation"):
        await db.execute_script(
            f"CREATE UNIQUE INDEX {kind}_rel ON player_{kind}_relationships "
            f"(player_id, {kind}_id, relationship) WHERE NOT ended;")
    await Player.create(uuid="p1", name="Steve")
    for uuid in ("t1", "t2"):
        await Town.create(uuid=uuid, name=uuid)
    await Nation.create(uuid="n1", name="n1")
    api.add_player("p1", **player)


async def current(model):
    return {r.relationship for r in await model.filter(ended=False)}


def test_mayor_and_king_relationships(api, run):
    async def scenario():
        await make_world(api, town="t1", nation="n1", mayor=True, king=True)
        await check_relationships(api, ["p1"])
        await check_relationships(api, ["p1"])  # repeating must not duplicate
        assert await current(PlayerTownRelationship) == {
            PlayerRelationship.CITIZEN, PlayerRelationship.MAYOR}
        assert await current(PlayerNationRelationship) == {
            PlayerRelationship.CITIZEN, PlayerRelationship.KING}
        assert await PlayerTownRelationship.all().count() == 2
    run(scenario)


@pytest.mark.parametrize("new_town", ["t2", None], ids=["moves", "leaves"])
def test_old_town_relationship_ends(api, run, new_town):
    async def scenario():
        await make_world(api, town="t1")
        await check_relationships(api, ["p1"])
        api.players["p1"]["town"]["uuid"] = new_town
        await check_relationships(api, ["p1"])
        old_town = await Town.get(uuid="t1")
        assert (await PlayerTownRelationship.get(town=old_town)).ended
    run(scenario)


def test_recency_checks_empties_queue(api, run):
    async def scenario():
        api.add_player("p1")
        manager = RelationshipManager()
        manager.add_to_priority_queue(["p1"])
        await recency_checks(api, manager)
        assert manager.get_short_queue() == []
    run(scenario)


def test_refresh_queue_holds_active_players_once(run):
    async def scenario():
        await Player.create(uuid="on", name="a", active=True)
        await Player.create(uuid="off", name="b", active=False)
        manager = RelationshipManager()
        await refresh_queue(manager)
        await refresh_queue(manager)
        assert manager.get_long_queue() == ["on"]
    run(scenario)


def test_format_uuid():
    assert format_uuid(UUID.replace("-", "")) == UUID
    assert format_uuid(UUID) == UUID


def test_failed_request_returns_empty_list(api, run):
    async def scenario():
        response = FakeResponse({"error": "busy"})
        response.status = 500
        api.post = lambda url, **kwargs: response
        assert await post_request(api, "players", ["p1"]) == []
    run(scenario)


def test_api_key_is_only_sent_to_the_api(api, run):
    async def scenario():
        await post_request(api, "players", [])
        await get_request(api, "online")
        await position_request(api)
        sent = [headers for _, headers in api.sent_headers]
        assert sent == [HEADER, HEADER, None]
        assert HEADER["Authorization"].startswith("Bearer ")
    run(scenario)
