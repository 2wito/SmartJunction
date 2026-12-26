import sqlite3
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


class SqliteAlertRepository:
    """Stores alerts. The caller controls the transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def get(self, alert_id: int) -> Alert | None:
        row = self._connection.execute(
            "SELECT * FROM alerts WHERE id = ?", (alert_id,)
        ).fetchone()
        return _to_alert(row) if row else None

    def has_active(self, intersection_id: int) -> bool:
        row = self._connection.execute(
            "SELECT 1 FROM alerts WHERE intersection_id = ? AND status = 'ACTIVE'",
            (intersection_id,),
        ).fetchone()
        return row is not None

    def add_active(self, intersection_id: int, created_at: datetime) -> Alert:
        row = self._connection.execute(
            """
            INSERT INTO alerts (intersection_id, status, created_at)
            VALUES (?, 'ACTIVE', ?)
            RETURNING *
            """,
            (intersection_id, to_utc_text(created_at)),
        ).fetchone()
        return _to_alert(row)

    def update(self, alert: Alert) -> None:
        acknowledged_at = alert.acknowledged_at
        self._connection.execute(
            "UPDATE alerts SET status = ?, acknowledged_at = ? WHERE id = ?",
            (
                alert.status,
                to_utc_text(acknowledged_at) if acknowledged_at else None,
                alert.id,
            ),
        )

    def list_active(self) -> list[Alert]:
        rows = self._connection.execute(
            "SELECT * FROM alerts WHERE status = 'ACTIVE' ORDER BY id DESC"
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
    )
