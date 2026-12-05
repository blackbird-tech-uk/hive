"""Add event organization ownership."""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "e81c3a7d902b"
down_revision = "d84f2a61c903"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("events", sa.Column(
        "organization_id", postgresql.UUID(as_uuid=True), nullable=True,
    ))
    op.create_foreign_key(
        "fk_events_organization", "events", "organizations",
        ["organization_id"], ["id"], ondelete="RESTRICT",
    )
    op.create_index("ix_events_organization_id", "events", ["organization_id"])


def downgrade() -> None:
    op.drop_index("ix_events_organization_id", table_name="events")
    op.drop_constraint("fk_events_organization", "events", type_="foreignkey")
    op.drop_column("events", "organization_id")
