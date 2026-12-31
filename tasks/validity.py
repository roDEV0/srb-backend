from datetime import datetime, timezone, timedelta

from aiohttp import ClientSession

from models.base import Player
from requester import post_request
from models.events.player_events import InactiveKickEvent
from tasks.relationships import RelationshipManager

from tortoise.transactions import in_transaction


async def refresh_queue(manager: RelationshipManager):
    active_players = await Player.filter(active=True).all()
    manager.flush_long_queue()
    manager.add_to_long_queue([player.uuid for player in active_players if player.uuid not in manager.get_long_queue()])

async def check_validity(session: ClientSession, manager: RelationshipManager):
    to_check = manager.get_long_queue()
    player_data = await post_request(session, 'players', to_check)

    if not player_data:
        return

    instances = await Player.filter(uuid__in=to_check, active=True).all()
    instances_map = {player.uuid: player for player in instances}

    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    inactive_players = []
    new_events = []

    for data in player_data:
        player = instances_map.get(data['uuid'])
        if player is None:
            continue

        last_online_ms = data['timestamps'].get('lastOnline')
        if last_online_ms is None:
            continue
        last_online = datetime.fromtimestamp(last_online_ms / 1000, tz=timezone.utc)
        if last_online < cutoff:
            player.active = False
            inactive_players.append(player)
            new_events.append(InactiveKickEvent(player=player, last_online=last_online))

    if inactive_players:
        async with in_transaction():
            await Player.bulk_update(inactive_players, fields=['active'])
            await InactiveKickEvent.bulk_create(new_events)
