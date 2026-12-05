"""Add approved application versions.

Revision ID: d84f2a61c903
Revises: 7c2a91d4e6f8
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "d84f2a61c903"
down_revision = "7c2a91d4e6f8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "approved_app_versions",
        sa.Column("organization_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("package_name", sa.String(255), primary_key=True),
        sa.Column("minimum_version_code", sa.BigInteger(), nullable=False),
        sa.Column("version_name", sa.String(100), nullable=True),
        sa.Column("approved_by_user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id"), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True),
                  server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "minimum_version_code > 0 AND minimum_version_code <= 9007199254740991",
            name="ck_approved_app_version_code",
        ),
    )
    op.execute("ALTER TABLE approved_app_versions ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("approved_app_versions")
