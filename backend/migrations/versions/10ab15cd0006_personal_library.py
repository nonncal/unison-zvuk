"""Let signed-in listeners keep their tracks after a room closes."""

import sqlalchemy as sa
from alembic import op

revision = "10ab15cd0006"
down_revision = "10ab15cd0005"
branch_labels = None
depends_on = None

SCOPE = (
    "(scope = 'catalog' AND room_id IS NULL) "
    "OR (scope = 'room' AND room_id IS NOT NULL) "
    "OR (scope = 'library' AND room_id IS NULL AND user_id IS NOT NULL)"
)


def upgrade() -> None:
    op.add_column("tracks", sa.Column("user_id", sa.Uuid()))
    op.create_foreign_key(
        op.f("fk_tracks_user_id_users"), "tracks", "users", ["user_id"], ["id"], ondelete="SET NULL"
    )
    op.create_index(op.f("ix_tracks_user_id"), "tracks", ["user_id"])
    op.drop_constraint(op.f("ck_tracks_scope"), "tracks", type_="check")
    op.create_check_constraint(op.f("ck_tracks_scope"), "tracks", SCOPE)


def downgrade() -> None:
    op.execute("DELETE FROM tracks WHERE scope = 'library'")
    op.drop_constraint(op.f("ck_tracks_scope"), "tracks", type_="check")
    op.create_check_constraint(
        op.f("ck_tracks_scope"),
        "tracks",
        "(scope = 'catalog' AND room_id IS NULL) OR (scope = 'room' AND room_id IS NOT NULL)",
    )
    op.drop_index(op.f("ix_tracks_user_id"), "tracks")
    op.drop_constraint(op.f("fk_tracks_user_id_users"), "tracks", type_="foreignkey")
    op.drop_column("tracks", "user_id")
