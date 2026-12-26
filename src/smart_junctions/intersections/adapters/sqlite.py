import sqlite3
from datetime import datetime

from smart_junctions.intersections.domain.intersection import (
    Intersection,
    IntersectionStatus,
    TrafficLevel,
)
from smart_junctions.shared.database import to_utc_text

SCHEMA = """
CREATE TABLE IF NOT EXISTS intersections (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL CHECK (trim(name) <> ''),
    status        TEXT NOT NULL CHECK (status IN ('ONLINE', 'OFFLINE')),
    traffic_level TEXT NOT NULL CHECK (traffic_level IN ('LOW', 'MED', 'HIGH')),
    updated_at    TEXT NOT NULL
) STRICT
"""


def create_schema(connection: sqlite3.Connection) -> None:
    connection.execute(SCHEMA)


class SqliteIntersectionRepository:
    """Stores intersections. The caller controls the transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def list_all(self) -> list[Intersection]:
        rows = self._connection.execute("SELECT * FROM intersections ORDER BY id")
        return [_to_intersection(row) for row in rows]

    def get(self, intersection_id: int) -> Intersection | None:
        row = self._connection.execute(
            "SELECT * FROM intersections WHERE id = ?", (intersection_id,)
        ).fetchone()
        return _to_intersection(row) if row else None

    def save(self, intersection: Intersection) -> None:
        self._connection.execute(
            """
            INSERT INTO intersections (id, name, status, traffic_level, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                name = excluded.name,
                status = excluded.status,
                traffic_level = excluded.traffic_level,
                updated_at = excluded.updated_at
            """,
            (
                intersection.id,
                intersection.name,
                intersection.status,
                intersection.traffic_level,
                to_utc_text(intersection.updated_at),
            ),
        )


def _to_intersection(row: sqlite3.Row) -> Intersection:
    return Intersection(
        id=row["id"],
        name=row["name"],
        status=IntersectionStatus(row["status"]),
        traffic_level=TrafficLevel(row["traffic_level"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )
