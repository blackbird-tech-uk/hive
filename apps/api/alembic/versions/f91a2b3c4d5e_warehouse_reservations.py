"""Separate future reservations from physical dispatch."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision = "f91a2b3c4d5e"
down_revision = "e81c3a7d902b"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "reservations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organization_id", UUID(as_uuid=True), sa.ForeignKey("organizations.id"), nullable=False
        ),
        sa.Column("device_id", UUID(as_uuid=True), sa.ForeignKey("devices.id"), nullable=False),
        sa.Column("event_id", UUID(as_uuid=True), sa.ForeignKey("events.id"), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column(
            "assignment_id", UUID(as_uuid=True), sa.ForeignKey("assignments.id"), nullable=True
        ),
        sa.CheckConstraint("end_date >= start_date", name="reservation_date_order"),
    )
    for field in ("organization_id", "device_id", "event_id"):
        op.create_index(f"ix_reservations_{field}", "reservations", [field])


def downgrade():
    op.drop_table("reservations")
