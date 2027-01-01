from tortoise import migrations
from tortoise.migrations import operations as ops
from tortoise.migrations.constraints import UniqueConstraint

class Migration(migrations.Migration):
    dependencies = [("models", "0001_initial")]

    operations = [
        ops.AddConstraint(
            model_name=f"Player{kind.title()}Relationship",
            constraint=UniqueConstraint(
                fields=("player", kind, "relationship"),
                condition="NOT ended",
                name=f"player_{kind}_relationships_unique",
            ),
        )
        for kind in ("town", "nation")
    ]
