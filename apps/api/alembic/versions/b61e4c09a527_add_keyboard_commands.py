"""Add keyboard management command types.

Revision ID: b61e4c09a527
Revises: 7c2a91d4e6f8
"""

from alembic import op

revision = "b61e4c09a527"
down_revision = "7c2a91d4e6f8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute(
            "ALTER TYPE device_command_type "
            "ADD VALUE IF NOT EXISTS 'DISABLE_KEYBOARD'"
        )
        op.execute(
            "ALTER TYPE device_command_type "
            "ADD VALUE IF NOT EXISTS 'RESTORE_KEYBOARD'"
        )


def downgrade() -> None:
    # Retain enum values to preserve existing command history.
    pass
