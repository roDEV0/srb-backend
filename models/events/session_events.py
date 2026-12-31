from tortoise import fields
from .event import Event

class DisappearEvent(Event):
    player = fields.ForeignKey("models.Player", on_delete=fields.CASCADE, related_name="disappear_events")
    x = fields.IntField(null=False)
    y = fields.IntField(null=False)
    z = fields.IntField(null=False)

    class Meta:
        table = "disappear_events"

class AppearEvent(Event):
    player = fields.ForeignKey("models.Player", on_delete=fields.CASCADE, related_name="appear_events")
    x = fields.IntField(null=False)
    y = fields.IntField(null=False)
    z = fields.IntField(null=False)

    class Meta:
        table = "appear_events"
