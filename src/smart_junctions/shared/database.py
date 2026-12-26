import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path


BUSY_TIMEOUT_SECONDS = 5


def connect(path: str | Path) -> sqlite3.Connection:
    """Open a connection that waits a few seconds for a locked database."""
    # FastAPI may run one request's steps on different threads, one at a time.
    connection = sqlite3.connect(
        path,
        timeout=BUSY_TIMEOUT_SECONDS,
        autocommit=True,
        check_same_thread=False,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def to_utc_text(value: datetime) -> str:
    """Format a time for storage. All stored times are UTC."""
    if value.utcoffset() is None:
        raise ValueError("time must include a timezone")
    return value.astimezone(UTC).isoformat()


def is_busy(error: sqlite3.Error) -> bool:
    """Tell whether the operation failed only because the database was locked."""
    code = getattr(error, "sqlite_errorcode", None)
    # The low byte is the primary code; extended codes add detail above it.
    return code is not None and code & 0xFF == sqlite3.SQLITE_BUSY


@contextmanager
def transaction(connection: sqlite3.Connection) -> Iterator[None]:
    """Commit everything in the block, or roll all of it back on an error.

    BEGIN IMMEDIATE takes the write lock before the first read, so two
    simultaneous read-then-write operations cannot both act on the old state.
    """
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
        connection.execute("COMMIT")
    except BaseException:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
