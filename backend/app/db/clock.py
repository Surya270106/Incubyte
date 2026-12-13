from collections.abc import Callable
from datetime import datetime
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.orm import Session

DatabaseClockReader = Callable[[Session], datetime]


def read_postgres_clock(session: Session) -> datetime:
    database_now = session.scalar(select(func.clock_timestamp()))
    if database_now is None:
        raise RuntimeError("PostgreSQL did not return its current time.")
    return cast(datetime, database_now)
