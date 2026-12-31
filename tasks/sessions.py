import asyncio
import time
from dataclasses import dataclass
from datetime import datetime, timezone

import aiohttp
from loguru import logger

from models.base import Player
from models.events.player_events import UsernameChangeEvent
from models.events.session_events import AppearEvent, DisappearEvent
from models.session import ActiveSession, Session
from requester import get_request, position_request, post_request
from tasks.relationships import RelationshipManager

logger.add("main.log", format="{time} {level} {message}", rotation="10 MB")

SAVE_EVERY = 6


class SessionManager:
    def __init__(self) -> None:
        self.active: dict[str, LocalActiveSession] = {}
        self.polls = 0

    def end_session(self, uuid: str):
        session = self.active.pop(uuid, None)
        return session.end() if session else None


@dataclass
class LocalActiveSession:
    player_uuid: str
    start_time: datetime
    positions: list[dict]
    database_instance: ActiveSession
    hidden: bool

    @classmethod
    def from_active_session(cls, session: ActiveSession):
        return cls(
            player_uuid=session.uuid,
            start_time=session.start_time,
            positions=list(session.positions),
            database_instance=session,
            hidden=session.hidden,
        )

    def append_position(self, position: dict) -> None:
        self.positions.append(position)

    def end(self) -> dict:
        end_time = datetime.now(timezone.utc)

        return {
            "database_object": self.database_instance,
            "positions": self.positions,
            "start_time": self.start_time,
            "end_time": end_time,
        }


async def handle_new_players(session: aiohttp.ClientSession, new: list[str]):
    if not new:
        return []
    logger.info(f"{len(new)} new players have been noticed")
    data = await post_request(session, "players", new)
    new_instances = [
        Player(
            uuid=player["uuid"],
            name=player["name"],
            playtime=None,
            joined=datetime.fromtimestamp(
                player["timestamps"]["registered"] / 1000, tz=timezone.utc
            ),
            gold=player["stats"]["balance"],
        )
        for player in data
    ]
    await Player.bulk_create(new_instances)

    return await Player.filter(uuid__in=[player.uuid for player in new_instances])


def format_uuid(uuid: str) -> str:
    if "-" in uuid:
        return uuid
    return f"{uuid[:8]}-{uuid[8:12]}-{uuid[12:16]}-{uuid[16:20]}-{uuid[20:]}"


async def check_new_name(instance: Player, data: dict):
    if instance.name != data["name"]:
        new_event = UsernameChangeEvent(
            player=instance,
            old_username=instance.name,
            new_username=data["name"],
        )

        await new_event.save()

    return data["name"]


async def compare_active_sessions(
    session: aiohttp.ClientSession,
    manager: SessionManager,
    relationships: RelationshipManager,
):
    logger.info("Starting the compare active sessions process")
    started = time.perf_counter()
    online_players, positions = await asyncio.gather(
        get_request(session, "online"), position_request(session)
    )
    if not online_players or not positions:
        return

    uuids = set(item["uuid"] for item in online_players["players"])

    position_map = {
        format_uuid(player["uuid"]): {
            "x": player["x"],
            "y": player["y"],
            "z": player["z"],
        }
        for player in positions["players"]
        if player["world"] == "minecraft_overworld"
    }

    # New Players
    new_sessions = []
    new_uuids = uuids - set(manager.active)
    existing_sessions = await ActiveSession.filter(uuid__in=new_uuids)
    existing_session_map = {
        active_instance.uuid: active_instance for active_instance in existing_sessions
    }
    for uuid in new_uuids:
        if uuid not in existing_session_map:
            new_instance = ActiveSession(
                uuid=uuid, start_time=datetime.now(timezone.utc)
            )
            new_sessions.append(new_instance)
        else:
            new_instance = existing_session_map[uuid]
        manager.active[uuid] = LocalActiveSession.from_active_session(new_instance)
    await ActiveSession.bulk_create(new_sessions)

    # Lost Players
    lost_uuids = set(manager.active) - uuids
    existing_lost_players = await Player.filter(uuid__in=lost_uuids)
    existing_lost_players_map = {
        instance.uuid: instance for instance in existing_lost_players
    }

    for instance in await handle_new_players(
        session, [uuid for uuid in lost_uuids if uuid not in existing_lost_players_map]
    ):
        existing_lost_players_map[instance.uuid] = instance

    popped_data_by_uuid = {
        uuid: manager.end_session(uuid)
        for uuid in existing_lost_players_map
        if uuid in manager.active
    }

    ended_sessions = []

    for uuid, player in existing_lost_players_map.items():
        session_data = popped_data_by_uuid[uuid]

        if not session_data:
            continue

        ended_sessions.append(
            Session(
                player=player,
                start_time=session_data["start_time"],
                end_time=session_data["end_time"],
                playtime=session_data["end_time"] - session_data["start_time"],
                positions=session_data["positions"],
                gold=player.gold,
            )
        )

    await Session.bulk_create(ended_sessions)
    await ActiveSession.filter(uuid__in=list(popped_data_by_uuid)).delete()

    fetched_at = time.perf_counter()
    all_player_instances, all_player_data = await asyncio.gather(
        Player.filter(uuid__in=uuids),
        post_request(session, "players", list(uuids)),
    )
    logger.info(f"Player fetch took {time.perf_counter() - fetched_at:.2f}s")
    all_player_map = {player["uuid"]: player for player in all_player_data}

    for user in all_player_instances:
        if user.uuid in all_player_map:
            user_data = all_player_map[user.uuid]
            user.name = await check_new_name(user, user_data)
            user.gold = user_data["stats"]["balance"]
            user.active = True

    if all_player_instances:
        await Player.bulk_update(
            all_player_instances, fields=["name", "gold", "active"], batch_size=100
        )

    players = {p.uuid: p for p in all_player_instances}
    missing = [uuid for uuid in uuids if uuid not in players]
    for player in await handle_new_players(session, missing):
        players[player.uuid] = player

    save_positions = manager.polls % SAVE_EVERY == 0
    manager.polls += 1
    appeared, disappeared, saves = [], [], []

    for local in manager.active.values():
        player_inst = players.get(local.player_uuid)
        if player_inst is None:
            continue

        was_hidden = local.hidden
        current = position_map.get(local.player_uuid)

        if current:
            if local.hidden:
                appeared.append(AppearEvent(player=player_inst, **current))
                local.hidden = False
            local.append_position(
                {
                    "coordinates": current,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
        elif local.positions and not local.hidden:
            disappeared.append(
                DisappearEvent(player=player_inst, **local.positions[-1]["coordinates"])
            )
            local.hidden = True

        changes = {}
        if local.hidden != was_hidden:
            changes["hidden"] = local.hidden
        if save_positions:
            changes["positions"] = local.positions
        if changes:
            saves.append(ActiveSession.filter(uuid=local.player_uuid).update(**changes))

    saved_at = time.perf_counter()
    if appeared:
        await AppearEvent.bulk_create(appeared)
    if disappeared:
        await DisappearEvent.bulk_create(disappeared)
    await asyncio.gather(*saves)
    logger.info(
        f"Saving took {time.perf_counter() - saved_at:.2f}s, poll took {time.perf_counter() - started:.2f}s"
    )

    logger.info("Completed the compare active sessions process")

    relationships.add_to_priority_queue(
        [uuid for uuid in uuids if uuid not in relationships.priority_queue]
    )
