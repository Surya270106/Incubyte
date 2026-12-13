"""Create the events table."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_create_events"
down_revision: Union[str, None] = "0001_create_users"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("venue", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ticket_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_seats", sa.Integer(), nullable=False),
        sa.Column("available_seats", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("name ~ '[^[:space:]]'", name="ck_events_name_nonempty"),
        sa.CheckConstraint("venue ~ '[^[:space:]]'", name="ck_events_venue_nonempty"),
        sa.CheckConstraint("category ~ '[^[:space:]]'", name="ck_events_category_nonempty"),
        sa.CheckConstraint("ticket_price >= 0", name="ck_events_ticket_price_nonnegative"),
        sa.CheckConstraint("total_seats > 0", name="ck_events_total_seats_positive"),
        sa.CheckConstraint("available_seats >= 0", name="ck_events_available_seats_nonnegative"),
        sa.CheckConstraint(
            "available_seats <= total_seats", name="ck_events_available_seats_lte_total"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_code", name="uq_events_event_code"),
    )


def downgrade() -> None:
    op.drop_table("events")
