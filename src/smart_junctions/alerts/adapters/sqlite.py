import sqlite3
from datetime import datetime

from smart_junctions.alerts.domain.alert import Alert, AlertKind, AlertStatus
from smart_junctions.shared.database import to_utc_text

KIND_CHECK = "CHECK (kind IN ('HIGH_TRAFFIC', 'OFFLINE'))"
ONGOING_CHECK = "CHECK (ongoing IN (0, 1))"

# No foreign key to intersections: that table belongs to another module.
TABLE = f"""
CREATE TABLE IF NOT EXISTS alerts (
    id              INTEGER PRIMARY KEY,
    intersection_id INTEGER NOT NULL,
    kind            TEXT NOT NULL {KIND_CHECK},
    status          TEXT NOT NULL CHECK (status IN ('ACTIVE', 'ACKNOWLEDGED')),
    created_at      TEXT NOT NULL,
    acknowledged_at TEXT,
    ongoing         INTEGER NOT NULL {ONGOING_CHECK},
    CHECK ((status = 'ACKNOWLEDGED') = (acknowledged_at IS NOT NULL))
) STRICT
"""

INDEXES = (
    """
    CREATE UNIQUE INDEX IF NOT EXISTS one_active_alert_per_problem
    ON alerts (intersection_id, kind) WHERE status = 'ACTIVE'
    """,
    """
    CREATE INDEX IF NOT EXISTS alerts_by_problem ON alerts (intersection_id, kind)
    """,
    # Keeps the active list fast when many old alerts have accumulated.
    """
    CREATE INDEX IF NOT EXISTS alerts_needing_attention ON alerts (id)
    WHERE status = 'ACTIVE' OR ongoing = 1
    """,
)


def create_schema(connection: sqlite3.Connection) -> None:
    """Create the table, or upgrade one from an older version."""
    connection.execute(TABLE)
    _upgrade_table(connection)
    for index in INDEXES:
        connection.execute(index)


def _upgrade_table(connection: sqlite3.Connection) -> None:
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(alerts)")}
    if "kind" in columns:
        return
    if "traffic_high" in columns:
        connection.execute("ALTER TABLE alerts RENAME COLUMN traffic_high TO ongoing")
    else:
        connection.execute(
            f"ALTER TABLE alerts ADD COLUMN ongoing INTEGER NOT NULL DEFAULT 0"
            f" {ONGOING_CHECK}"
        )
    connection.execute(
        f"ALTER TABLE alerts ADD COLUMN kind TEXT NOT NULL DEFAULT 'HIGH_TRAFFIC'"
        f" {KIND_CHECK}"
    )
    connection.execute("DROP INDEX IF EXISTS one_active_alert_per_intersection")


class SqliteAlertRepository:
    """Stores alerts. The caller controls the transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def get(self, alert_id: int) -> Alert | None:
        row = self._connection.execute(
            "SELECT * FROM alerts WHERE id = ?", (alert_id,)
        ).fetchone()
        return _to_alert(row) if row else None

    def latest_for(self, intersection_id: int, kind: AlertKind) -> Alert | None:
        row = self._connection.execute(
            """
            SELECT * FROM alerts WHERE intersection_id = ? AND kind = ?
            ORDER BY id DESC LIMIT 1
            """,
            (intersection_id, kind),
        ).fetchone()
        return _to_alert(row) if row else None

    def add_active(
        self, intersection_id: int, kind: AlertKind, created_at: datetime
    ) -> Alert:
        row = self._connection.execute(
            """
            INSERT INTO alerts (intersection_id, kind, status, created_at, ongoing)
            VALUES (?, ?, 'ACTIVE', ?, 1)
            RETURNING *
            """,
            (intersection_id, kind, to_utc_text(created_at)),
        ).fetchone()
        return _to_alert(row)

    def update(self, alert: Alert) -> None:
        acknowledged_at = alert.acknowledged_at
        self._connection.execute(
            """
            UPDATE alerts SET status = ?, acknowledged_at = ?, ongoing = ?
            WHERE id = ?
            """,
            (
                alert.status,
                to_utc_text(acknowledged_at) if acknowledged_at else None,
                int(alert.ongoing),
                alert.id,
            ),
        )

    def list_active(self) -> list[Alert]:
        rows = self._connection.execute(
            """
            SELECT * FROM alerts WHERE status = 'ACTIVE' OR ongoing = 1
            ORDER BY status = 'ACKNOWLEDGED', id DESC
            """
        )
        return [_to_alert(row) for row in rows]


def _to_alert(row: sqlite3.Row) -> Alert:
    acknowledged_at = row["acknowledged_at"]
    return Alert(
        id=row["id"],
        intersection_id=row["intersection_id"],
        kind=AlertKind(row["kind"]),
        status=AlertStatus(row["status"]),
        created_at=datetime.fromisoformat(row["created_at"]),
        acknowledged_at=(
            datetime.fromisoformat(acknowledged_at) if acknowledged_at else None
        ),
        ongoing=bool(row["ongoing"]),
    )
