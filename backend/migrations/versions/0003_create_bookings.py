"""Create the bookings table."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_create_bookings"
down_revision: Union[str, None] = "0002_create_events"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "bookings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tickets", sa.Integer(), nullable=False),
        sa.Column("ticket_price_at_booking", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "booked_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=20), server_default="confirmed", nullable=False),
        sa.CheckConstraint("tickets > 0", name="ck_bookings_tickets_positive"),
        sa.CheckConstraint(
            "ticket_price_at_booking >= 0", name="ck_bookings_ticket_price_nonnegative"
        ),
        sa.CheckConstraint("total_price >= 0", name="ck_bookings_total_price_nonnegative"),
        sa.CheckConstraint("status IN ('confirmed', 'cancelled')", name="ck_bookings_status_valid"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bookings_user_booked_at_id", "bookings", ["user_id", "booked_at", "id"])
    op.create_index("ix_bookings_event_id", "bookings", ["event_id"])


def downgrade() -> None:
    op.drop_index("ix_bookings_event_id", table_name="bookings")
    op.drop_index("ix_bookings_user_booked_at_id", table_name="bookings")
    op.drop_table("bookings")
