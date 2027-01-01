from tortoise import migrations
from tortoise.migrations import operations as ops
import functools
from json import dumps, loads
from models.events.reason import EventReason
from models.relationships.relationship import PlayerRelationship
from tortoise.fields.base import OnDelete
from tortoise import fields
from tortoise.migrations.constraints import UniqueConstraint

class Migration(migrations.Migration):
    initial = True

    operations = [
        ops.CreateModel(
            name='ActiveSession',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('uuid', fields.CharField(unique=True, max_length=64)),
                ('positions', fields.JSONField(default=[], encoder=functools.partial(dumps, separators=(',', ':')), decoder=loads)),
                ('start_time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('hidden', fields.BooleanField(default=False)),
            ],
            options={'table': 'active_sessions', 'app': 'models', 'pk_attr': 'id'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='Nation',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('uuid', fields.CharField(unique=True, max_length=64)),
                ('name', fields.CharField(max_length=64)),
                ('created_at', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('gold', fields.IntField(null=True)),
            ],
            options={'table': 'nation', 'app': 'models', 'pk_attr': 'id'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='NationCollapseEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('nation', fields.ForeignKeyField('models.Nation', source_field='nation_id', db_constraint=True, to_field='id', related_name='collapsed', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'nation_collapse_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='NationMergedEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('nation', fields.ForeignKeyField('models.Nation', source_field='nation_id', db_constraint=True, to_field='id', related_name='contains', on_delete=OnDelete.CASCADE)),
                ('merged_in', fields.ForeignKeyField('models.Nation', source_field='merged_in_id', db_constraint=True, to_field='id', related_name='merged_in', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'nation_merged_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='NationNameChangeEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('nation', fields.ForeignKeyField('models.Nation', source_field='nation_id', db_constraint=True, to_field='id', related_name='previous_names', on_delete=OnDelete.CASCADE)),
                ('old_name', fields.CharField(null=True, max_length=64)),
                ('new_name', fields.CharField(null=True, max_length=64)),
            ],
            options={'table': 'nation_name_change_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='Player',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('uuid', fields.CharField(unique=True, max_length=64)),
                ('name', fields.CharField(max_length=64)),
                ('playtime', fields.TimeDeltaField(null=True)),
                ('joined', fields.DatetimeField(null=True, auto_now=False, auto_now_add=False)),
                ('gold', fields.IntField(null=True)),
                ('active', fields.BooleanField(default=True)),
            ],
            options={'table': 'player', 'app': 'models', 'pk_attr': 'id'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='AppearEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('player', fields.ForeignKeyField('models.Player', source_field='player_id', db_constraint=True, to_field='id', related_name='appear_events', on_delete=OnDelete.CASCADE)),
                ('x', fields.IntField()),
                ('y', fields.IntField()),
                ('z', fields.IntField()),
            ],
            options={'table': 'appear_events', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='DisappearEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('player', fields.ForeignKeyField('models.Player', source_field='player_id', db_constraint=True, to_field='id', related_name='disappear_events', on_delete=OnDelete.CASCADE)),
                ('x', fields.IntField()),
                ('y', fields.IntField()),
                ('z', fields.IntField()),
            ],
            options={'table': 'disappear_events', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='InactiveKickEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('player', fields.ForeignKeyField('models.Player', source_field='player_id', db_constraint=True, to_field='id', related_name='inactive_kicks', on_delete=OnDelete.CASCADE)),
                ('last_online', fields.DatetimeField(auto_now=False, auto_now_add=False)),
            ],
            options={'table': 'inactive_kick_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='KingChangeEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('nation', fields.ForeignKeyField('models.Nation', source_field='nation_id', db_constraint=True, to_field='id', related_name='previous_kingship', on_delete=OnDelete.CASCADE)),
                ('old_king', fields.ForeignKeyField('models.Player', source_field='old_king_id', db_constraint=True, to_field='id', related_name='previous_kingship', on_delete=OnDelete.CASCADE)),
                ('new_king', fields.ForeignKeyField('models.Player', source_field='new_king_id', db_constraint=True, to_field='id', related_name='king_history', on_delete=OnDelete.CASCADE)),
                ('reason', fields.CharEnumField(default=EventReason.TRANSFERRED, description='AFK: afk\nTRANSFERRED: transferred\nLEFT: left\nDISBANDED: disbanded', enum_type=EventReason, max_length=11)),
            ],
            options={'table': 'king_change_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='PlayerNationRelationship',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('player', fields.ForeignKeyField('models.Player', source_field='player_id', db_constraint=True, to_field='id', related_name='nation_relationships', on_delete=OnDelete.CASCADE)),
                ('nation', fields.ForeignKeyField('models.Nation', source_field='nation_id', db_constraint=True, to_field='id', related_name='player_relationships', on_delete=OnDelete.CASCADE)),
                ('relationship', fields.CharEnumField(default=PlayerRelationship.CITIZEN, description='CITIZEN: citizen\nMAYOR: mayor\nKING: king\nOUTLAWED: outlawed\nTRUSTED: trusted\nNOMAD: nomad', enum_type=PlayerRelationship, max_length=8)),
                ('established', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('ended', fields.BooleanField(default=False)),
            ],
            options={'table': 'player_nation_relationships', 'app': 'models', 'constraints': [UniqueConstraint(fields=('player', 'nation', 'relationship'), name='player_nation_relationships_unique', condition='NOT ended')], 'pk_attr': 'id'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='Session',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('player', fields.ForeignKeyField('models.Player', source_field='player_id', db_constraint=True, to_field='id', related_name='session', on_delete=OnDelete.CASCADE)),
                ('start_time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('end_time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('playtime', fields.TimeDeltaField(null=True)),
                ('positions', fields.JSONField(default=[], encoder=functools.partial(dumps, separators=(',', ':')), decoder=loads)),
                ('gold', fields.IntField(default=0)),
            ],
            options={'table': 'sessions', 'app': 'models', 'pk_attr': 'id'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='Town',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('uuid', fields.CharField(unique=True, max_length=64)),
                ('name', fields.CharField(max_length=64)),
                ('town_blocks', fields.JSONField(null=True, encoder=functools.partial(dumps, separators=(',', ':')), decoder=loads)),
                ('created_at', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('gold', fields.IntField(null=True)),
            ],
            options={'table': 'town', 'app': 'models', 'pk_attr': 'id'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='CitizenJoinEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('player', fields.ForeignKeyField('models.Player', source_field='player_id', db_constraint=True, to_field='id', related_name='joined_towns', on_delete=OnDelete.CASCADE)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='citizen_history', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'citizen_join_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='CitizenLeaveEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('player', fields.ForeignKeyField('models.Player', source_field='player_id', db_constraint=True, to_field='id', related_name='previous_towns', on_delete=OnDelete.CASCADE)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='previous_citizens', on_delete=OnDelete.CASCADE)),
                ('reason', fields.CharEnumField(default=EventReason.LEFT, description='AFK: afk\nTRANSFERRED: transferred\nLEFT: left\nDISBANDED: disbanded', enum_type=EventReason, max_length=11)),
            ],
            options={'table': 'citizen_leave_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='MayorChangeEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='previous_mayorship', on_delete=OnDelete.CASCADE)),
                ('old_mayor', fields.ForeignKeyField('models.Player', source_field='old_mayor_id', db_constraint=True, to_field='id', related_name='previous_mayorship', on_delete=OnDelete.CASCADE)),
                ('new_mayor', fields.ForeignKeyField('models.Player', source_field='new_mayor_id', db_constraint=True, to_field='id', related_name='mayor_history', on_delete=OnDelete.CASCADE)),
                ('reason', fields.CharEnumField(default=EventReason.TRANSFERRED, description='AFK: afk\nTRANSFERRED: transferred\nLEFT: left\nDISBANDED: disbanded', enum_type=EventReason, max_length=11)),
            ],
            options={'table': 'mayor_change_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='NationCreatedEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('nation', fields.ForeignKeyField('models.Nation', source_field='nation_id', db_constraint=True, to_field='id', related_name='created', on_delete=OnDelete.CASCADE)),
                ('king', fields.ForeignKeyField('models.Player', source_field='king_id', db_constraint=True, to_field='id', related_name='created_nations', on_delete=OnDelete.CASCADE)),
                ('capitol', fields.ForeignKeyField('models.Town', source_field='capitol_id', db_constraint=True, to_field='id', related_name='created_nations', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'nation_created_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='NationDeletedEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('nation', fields.ForeignKeyField('models.Nation', source_field='nation_id', db_constraint=True, to_field='id', related_name='deleted', on_delete=OnDelete.CASCADE)),
                ('king', fields.ForeignKeyField('models.Player', source_field='king_id', db_constraint=True, to_field='id', related_name='deleted_nations', on_delete=OnDelete.CASCADE)),
                ('capitol', fields.ForeignKeyField('models.Town', source_field='capitol_id', db_constraint=True, to_field='id', related_name='deleted_nations', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'nation_deleted_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='PlayerTownRelationship',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('player', fields.ForeignKeyField('models.Player', source_field='player_id', db_constraint=True, to_field='id', related_name='town_relationships', on_delete=OnDelete.CASCADE)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='player_relationships', on_delete=OnDelete.CASCADE)),
                ('relationship', fields.CharEnumField(default=PlayerRelationship.CITIZEN, description='CITIZEN: citizen\nMAYOR: mayor\nKING: king\nOUTLAWED: outlawed\nTRUSTED: trusted\nNOMAD: nomad', enum_type=PlayerRelationship, max_length=8)),
                ('established', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('ended', fields.BooleanField(default=False)),
            ],
            options={'table': 'player_town_relationships', 'app': 'models', 'constraints': [UniqueConstraint(fields=('player', 'town', 'relationship'), name='player_town_relationships_unique', condition='NOT ended')], 'pk_attr': 'id'},
            bases=['Model'],
        ),
        ops.CreateModel(
            name='TownCollapseEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='collapsed', on_delete=OnDelete.CASCADE)),
                ('mayor', fields.ForeignKeyField('models.Player', source_field='mayor_id', db_constraint=True, to_field='id', related_name='ruined_towns', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'town_collapse_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='TownCreatedEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='creation_event', on_delete=OnDelete.CASCADE)),
                ('mayor', fields.ForeignKeyField('models.Player', source_field='mayor_id', db_constraint=True, to_field='id', related_name='created_towns', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'town_created_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='TownDeletedEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='deletion_event', on_delete=OnDelete.CASCADE)),
                ('mayor', fields.ForeignKeyField('models.Player', source_field='mayor_id', db_constraint=True, to_field='id', related_name='deleted_towns', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'town_deleted_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='TownJoinEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='joined_nations', on_delete=OnDelete.CASCADE)),
                ('nation', fields.ForeignKeyField('models.Nation', source_field='nation_id', db_constraint=True, to_field='id', related_name='town_history', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'town_join_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='TownLeaveEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='previous_nations', on_delete=OnDelete.CASCADE)),
                ('nation', fields.ForeignKeyField('models.Nation', source_field='nation_id', db_constraint=True, to_field='id', related_name='previous_towns', on_delete=OnDelete.CASCADE)),
                ('reason', fields.CharEnumField(default=EventReason.LEFT, description='AFK: afk\nTRANSFERRED: transferred\nLEFT: left\nDISBANDED: disbanded', enum_type=EventReason, max_length=11)),
            ],
            options={'table': 'town_leave_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='TownMergedEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='contains', on_delete=OnDelete.CASCADE)),
                ('merged_in', fields.ForeignKeyField('models.Town', source_field='merged_in_id', db_constraint=True, to_field='id', related_name='merged_in', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'town_merged_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='TownNameChangeEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='previous_names', on_delete=OnDelete.CASCADE)),
                ('old_name', fields.CharField(null=True, max_length=64)),
                ('new_name', fields.CharField(null=True, max_length=64)),
            ],
            options={'table': 'town_name_change_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='TownReclaimedEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('town', fields.ForeignKeyField('models.Town', source_field='town_id', db_constraint=True, to_field='id', related_name='reclaimed', on_delete=OnDelete.CASCADE)),
                ('mayor', fields.ForeignKeyField('models.Player', source_field='mayor_id', db_constraint=True, to_field='id', related_name='reclaimed_towns', on_delete=OnDelete.CASCADE)),
            ],
            options={'table': 'town_reclaimed_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
        ops.CreateModel(
            name='UsernameChangeEvent',
            fields=[
                ('id', fields.IntField(generated=True, primary_key=True, unique=True, db_index=True)),
                ('time', fields.DatetimeField(auto_now=False, auto_now_add=True)),
                ('player', fields.ForeignKeyField('models.Player', source_field='player_id', db_constraint=True, to_field='id', related_name='previous_usernames', on_delete=OnDelete.CASCADE)),
                ('old_username', fields.CharField(null=True, max_length=64)),
                ('new_username', fields.CharField(max_length=64)),
            ],
            options={'table': 'username_change_event', 'app': 'models', 'pk_attr': 'id'},
            bases=['Event'],
        ),
    ]
