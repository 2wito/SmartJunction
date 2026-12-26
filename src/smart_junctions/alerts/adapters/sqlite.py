import sqlite3
from collections.abc import Iterable
from datetime import datetime

from smart_junctions.alerts.domain.alert import Alert, AlertStatus
from smart_junctions.shared.database import to_utc_text

# No foreign key to intersections: that table belongs to another module.
SCHEMA = (
    """
    CREATE TABLE IF NOT EXISTS alerts (
        id              INTEGER PRIMARY KEY,
        intersection_id INTEGER NOT NULL,
        status          TEXT NOT NULL CHECK (status IN ('ACTIVE', 'ACKNOWLEDGED')),
        created_at      TEXT NOT NULL,
        acknowledged_at TEXT,
        traffic_high    INTEGER NOT NULL DEFAULT 0 CHECK (traffic_high IN (0, 1)),
        CHECK ((status = 'ACKNOWLEDGED') = (acknowledged_at IS NOT NULL))
    ) STRICT
    """,
    """
    CREATE UNIQUE INDEX IF NOT EXISTS one_active_alert_per_intersection
    ON alerts (intersection_id) WHERE status = 'ACTIVE'
    """,
)


def create_schema(connection: sqlite3.Connection) -> None:
    for statement in SCHEMA:
        connection.execute(statement)


def upgrade_schema(
    connection: sqlite3.Connection, high_intersection_ids: Iterable[int]
) -> None:
    """Add traffic_high to a database created before that column existed."""
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(alerts)")}
    if "traffic_high" in columns:
        return
    connection.execute(
        "ALTER TABLE alerts ADD COLUMN traffic_high INTEGER NOT NULL DEFAULT 0"
        " CHECK (traffic_high IN (0, 1))"
    )
    connection.executemany(
        """
        UPDATE alerts SET traffic_high = 1
        WHERE id = (SELECT max(id) FROM alerts WHERE intersection_id = ?)
        """,
        [(intersection_id,) for intersection_id in high_intersection_ids],
    )


class SqliteAlertRepository:
    """Stores alerts. The caller controls the transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def get(self, alert_id: int) -> Alert | None:
        row = self._connection.execute(
            "SELECT * FROM alerts WHERE id = ?", (alert_id,)
        ).fetchone()
        return _to_alert(row) if row else None

    def latest_for(self, intersection_id: int) -> Alert | None:
        row = self._connection.execute(
            "SELECT * FROM alerts WHERE intersection_id = ? ORDER BY id DESC LIMIT 1",
            (intersection_id,),
        ).fetchone()
        return _to_alert(row) if row else None

    def add_active(self, intersection_id: int, created_at: datetime) -> Alert:
        row = self._connection.execute(
            """
            INSERT INTO alerts (intersection_id, status, created_at, traffic_high)
            VALUES (?, 'ACTIVE', ?, 1)
            RETURNING *
            """,
            (intersection_id, to_utc_text(created_at)),
        ).fetchone()
        return _to_alert(row)

    def update(self, alert: Alert) -> None:
        acknowledged_at = alert.acknowledged_at
        self._connection.execute(
            """
            UPDATE alerts SET status = ?, acknowledged_at = ?, traffic_high = ?
            WHERE id = ?
            """,
            (
                alert.status,
                to_utc_text(acknowledged_at) if acknowledged_at else None,
                int(alert.traffic_high),
                alert.id,
            ),
        )

    def list_active(self) -> list[Alert]:
        rows = self._connection.execute(
            """
            SELECT * FROM alerts WHERE status = 'ACTIVE' OR traffic_high = 1
            ORDER BY status = 'ACKNOWLEDGED', id DESC
            """
        )
        return [_to_alert(row) for row in rows]


def _to_alert(row: sqlite3.Row) -> Alert:
    acknowledged_at = row["acknowledged_at"]
    return Alert(
        id=row["id"],
        intersection_id=row["intersection_id"],
        status=AlertStatus(row["status"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        acknowledged_at=(
            datetime.fromisoformat(acknowledged_at) if acknowledged_at else None
        ),
        traffic_high=bool(row["traffic_high"]),
    )
