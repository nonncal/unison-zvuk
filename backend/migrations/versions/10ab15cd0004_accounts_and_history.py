"""Add optional user accounts and playback history."""

import sqlalchemy as sa
from alembic import op

revision = "10ab15cd0004"
down_revision = "10ab15cd0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("display_name", sa.String(32), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
    )
    for table in ("sessions", "participants"):
        op.add_column(table, sa.Column("user_id", sa.Uuid()))
        op.create_foreign_key(
            f"fk_{table}_user_id_users", table, "users", ["user_id"], ["id"], ondelete="SET NULL"
        )
        op.create_index(f"ix_{table}_user_id", table, ["user_id"])
    op.create_table(
        "room_plays",
        sa.Column(
            "room_id", sa.Uuid(), sa.ForeignKey("rooms.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column(
            "track_id", sa.Uuid(), sa.ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("played_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "listening_history",
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("track_id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("artist", sa.String(200), nullable=False),
        sa.Column("duration_ms", sa.BigInteger()),
        sa.Column("played_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_listening_history_played_at", "listening_history", ["played_at"])


def downgrade() -> None:
    op.drop_table("listening_history")
    op.drop_table("room_plays")
    for table in ("participants", "sessions"):
        op.drop_index(f"ix_{table}_user_id", table_name=table)
        op.drop_constraint(f"fk_{table}_user_id_users", table, type_="foreignkey")
        op.drop_column(table, "user_id")
    op.drop_table("users")
