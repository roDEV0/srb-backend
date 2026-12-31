"""Tests for every SSE event, plus the username and inactivity tasks."""

from datetime import datetime, timezone

import pytest

from models.base import Nation, Player, Town
from models.events.nation_events import (
    KingChangeEvent,
    NationCreatedEvent,
    NationDeletedEvent,
    NationMergedEvent,
    NationNameChangeEvent,
)
from models.events.player_events import InactiveKickEvent, UsernameChangeEvent
from models.events.reason import EventReason
from models.events.town_events import (
    MayorChangeEvent,
    TownCollapseEvent,
    TownCreatedEvent,
    TownDeletedEvent,
    TownMergedEvent,
    TownNameChangeEvent,
    TownReclaimedEvent,
)
from sse.sse import handle_event
from tasks.relationships import RelationshipManager
from tasks.sessions import SessionManager, compare_active_sessions
from tasks.validity import check_validity
from tests.conftest import event


# Payload shapes follow https://earthmc.net/docs/api#server-sent-events-sse
def ref(uuid, name="Name"):
    return {"name": name, "uuid": uuid}


def town_mayor(model):
    return (
        model,
        {"town": ref("t1"), "mayor": ref("p1")},
        {"town": "t1", "mayor": "p1"},
    )


def nation_king_capitol(model):
    return (
        model,
        {"nation": ref("n1"), "king": ref("p1"), "capital": ref("t1")},
        {"nation": "n1", "king": "p1", "capitol": "t1"},
    )


# event name -> (saved model, payload, {field on saved row: expected uuid})
CASES = {
    "TownCreated": town_mayor(TownCreatedEvent),
    "TownDeleted": town_mayor(TownDeletedEvent),
    "TownRuined": (
        TownCollapseEvent,
        {"town": ref("t1"), "oldMayor": ref("p1")},
        {"town": "t1", "mayor": "p1"}
    ),
    "TownReclaimed": (
        TownReclaimedEvent,
        {"town": ref("t1"), "newMayor": ref("p1")},
        {"town": "t1", "mayor": "p1"}
    ),
    "TownMerged": (
        TownMergedEvent,
        {"remainingTown": ref("t1"), "oldTown": ref("t2")},
        {"town": "t1", "merged_in": "t2"},
    ),
    "TownRenamed": (
        TownNameChangeEvent,
        {"town": {"uuid": "t1", "name": "New"}, "oldName": "Old"},
        {"town": "t1"},
    ),
    "TownMayorChanged": (
        MayorChangeEvent,
        {"town": ref("t1"), "oldMayor": ref("p1"), "newMayor": ref("p2")},
        {"town": "t1", "old_mayor": "p1", "new_mayor": "p2"},
    ),
    "NationCreated": nation_king_capitol(NationCreatedEvent),
    "NationDeleted": nation_king_capitol(NationDeletedEvent),
    "NationMerged": (
        NationMergedEvent,
        {"remainingNation": ref("n1"), "oldNation": ref("n2")},
        {"nation": "n1", "merged_in": "n2"},
    ),
    "NationRenamed": (
        NationNameChangeEvent,
        {"nation": {"uuid": "n1", "name": "New"}, "oldName": "Old"},
        {"nation": "n1"},
    ),
    "NationKingChanged": (
        KingChangeEvent,
        {"nation": ref("n1"), "oldKing": ref("p1"), "newKing": ref("p2"),
                           "isCapitalChange": False},
        {"nation": "n1", "old_king": "p1", "new_king": "p2"},
    ),
}


# Every documented event carries a Unix timestamp in seconds
for _, payload, _ in CASES.values():
    payload["timestamp"] = 1774520132


def fill_api(api, old_last_online=0):
    api.add_player("p1", last_online_days=old_last_online)
    api.add_player("p2")
    for uuid in ("t1", "t2"):
        api.add_town(uuid)
    for uuid in ("n1", "n2"):
        api.add_nation(uuid)


async def fill_db():
    for uuid in ("p1", "p2"):
        await Player.create(uuid=uuid, name="Known")
    for uuid in ("t1", "t2"):
        await Town.create(uuid=uuid, name="Old")
    for uuid in ("n1", "n2"):
        await Nation.create(uuid=uuid, name="Old")


@pytest.mark.parametrize("known", [False, True], ids=["fetched", "in_db"])
@pytest.mark.parametrize("name", CASES)
def test_event_is_saved(api, run, name, known):
    model, payload, expected = CASES[name]

    async def scenario():
        fill_api(api)
        if known:
            await fill_db()
        await handle_event(event(name, payload), api)
        rows = await model.all()
        assert len(rows) == 1
        await rows[0].fetch_related(*expected)
        for field, uuid in expected.items():
            assert getattr(rows[0], field).uuid == uuid, field
        if "oldName" in payload:
            assert (rows[0].old_name, rows[0].new_name) == ("Old", "New")

    run(scenario)


@pytest.mark.parametrize("name", CASES)
def test_missing_data_saves_nothing(api, run, name):
    model, payload, _ = CASES[name]

    async def scenario():
        await handle_event(event(name, payload), api)  # API and DB are empty
        assert await model.all().count() == 0

    run(scenario)


@pytest.mark.parametrize(
    "days,reason",
    [
        (0, EventReason.TRANSFERRED),
        (29, EventReason.TRANSFERRED),
        (31, EventReason.AFK),
    ],
)
@pytest.mark.parametrize("name", ["TownMayorChanged", "NationKingChanged"])
def test_leader_change_reason(api, run, name, days, reason):
    model, payload, _ = CASES[name]

    async def scenario():
        fill_api(api, old_last_online=days)
        await handle_event(event(name, payload), api)
        assert (await model.get()).reason == reason

    run(scenario)


@pytest.mark.parametrize(
    "name,model", [("TownRenamed", Town), ("NationRenamed", Nation)]
)
def test_rename_updates_stored_name(api, run, name, model):
    async def scenario():
        await fill_db()
        await handle_event(event(name, CASES[name][1]), api)
        uuid = "t1" if model is Town else "n1"
        assert (await model.get(uuid=uuid)).name == "New"

    run(scenario)


@pytest.mark.parametrize("new_name,changes", [("NewName", 1), ("OldName", 0)])
def test_username_change(api, run, new_name, changes):
    async def scenario():
        await Player.create(uuid="p1", name="OldName")
        api.add_player("p1", name=new_name)
        api.online = {"p1"}
        await compare_active_sessions(api, SessionManager(), RelationshipManager())
        assert (await Player.get(uuid="p1")).name == new_name
        assert await UsernameChangeEvent.all().count() == changes

    run(scenario)


@pytest.mark.parametrize("days,kicks", [(29, 0), (31, 1)])
def test_inactive_kick(api, run, days, kicks):
    async def scenario():
        await Player.create(uuid="p1", name="Gone")
        api.add_player("p1", last_online_days=days)
        manager = RelationshipManager()
        manager.add_to_long_queue(["p1"])
        await check_validity(api, manager)
        assert await InactiveKickEvent.all().count() == kicks
        assert (await Player.get(uuid="p1")).active is (kicks == 0)

    run(scenario)


@pytest.mark.parametrize("missing", ["null", "omitted"])
def test_hidden_last_online_is_not_kicked(api, run, missing):
    """NPCs have a null lastOnline; players who opt out don't send it."""
    async def scenario():
        await Player.create(uuid="p1", name="Private")
        api.add_player("p1")
        if missing == "null":
            api.players["p1"]["timestamps"]["lastOnline"] = None
        else:
            del api.players["p1"]["timestamps"]["lastOnline"]
        manager = RelationshipManager()
        manager.add_to_long_queue(["p1"])
        await check_validity(api, manager)
        assert await InactiveKickEvent.all().count() == 0
    run(scenario)
