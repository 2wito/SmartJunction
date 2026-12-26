import sqlite3
from datetime import datetime

from smart_junctions.event_log.application.ports import EntryFilter
from smart_junctions.event_log.domain.entry import Entry, EntryType, StoredEntry
from smart_junctions.shared.database import to_utc_text

SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS event_log (
        id              INTEGER PRIMARY KEY,
        intersection_id INTEGER NOT NULL,
        type            TEXT NOT NULL
            CHECK (type IN ('TRAFFIC_CHANGED', 'WENT_OFFLINE', 'CAME_ONLINE')),
        occurred_at     TEXT NOT NULL,
        previous_level  TEXT CHECK (previous_level IN ('LOW', 'MED', 'HIGH')),
        current_level   TEXT CHECK (current_level IN ('LOW', 'MED', 'HIGH')),
        CHECK ((type = 'TRAFFIC_CHANGED') = (previous_level IS NOT NULL)),
        CHECK ((type = 'TRAFFIC_CHANGED') = (current_level IS NOT NULL))
    ) STRICT
    """,
    "CREATE INDEX IF NOT EXISTS event_log_by_time ON event_log (occurred_at)",
    """
    CREATE INDEX IF NOT EXISTS event_log_by_intersection
    ON event_log (intersection_id, occurred_at)
    """,
)


def create_schema(connection: sqlite3.Connection) -> None:
    for statement in SCHEMA:
        connection.execute(statement)


class SqliteEntryRepository:
    """Stores log entries. The caller controls the transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def add(self, entry: Entry) -> None:
        self._connection.execute(
            """
            INSERT INTO event_log
                (intersection_id, type, occurred_at, previous_level, current_level)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                entry.intersection_id,
                entry.type,
                to_utc_text(entry.occurred_at),
                entry.previous_level,
                entry.current_level,
            ),
        )

    def find(self, filter: EntryFilter, limit: int) -> list[StoredEntry]:
        # Only fixed text goes into the SQL. Values are passed as parameters.
        conditions: list[str] = []
        values: list[str | int] = []
        if filter.intersection_id is not None:
            conditions.append("intersection_id = ?")
            values.append(filter.intersection_id)
        if filter.start is not None:
            conditions.append("occurred_at >= ?")
            values.append(to_utc_text(filter.start))
        if filter.end is not None:
            conditions.append("occurred_at < ?")
            values.append(to_utc_text(filter.end))
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        rows = self._connection.execute(
            f"SELECT * FROM event_log {where}"
            " ORDER BY occurred_at DESC, id DESC LIMIT ?",
            (*values, limit),
        )
        return [_to_entry(row) for row in rows]


def _to_entry(row: sqlite3.Row) -> StoredEntry:
    return StoredEntry(
        id=row["id"],
        intersection_id=row["intersection_id"],
        type=EntryType(row["type"]),
        occurred_at=datetime.fromisoformat(row["occurred_at"]),
        previous_level=row["previous_level"],
        current_level=row["current_level"],
    )
