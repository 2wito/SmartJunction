"""Databases created by earlier versions keep working."""

from contextlib import closing

import pytest

from smart_junctions.alerts.adapters.sqlite import SqliteAlertRepository
from smart_junctions.alerts.domain.alert import AlertKind
from smart_junctions.bootstrap import Container
from smart_junctions.shared.database import connect

TIME = "2026-01-01T12:00:00+00:00"

INTERSECTIONS = f"""
CREATE TABLE intersections (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL CHECK (trim(name) <> ''),
    status        TEXT NOT NULL CHECK (status IN ('ONLINE', 'OFFLINE')),
    traffic_level TEXT NOT NULL CHECK (traffic_level IN ('LOW', 'MED', 'HIGH')),
    updated_at    TEXT NOT NULL
) STRICT;
INSERT INTO intersections VALUES
    (1, 'a', 'ONLINE', 'HIGH', '{TIME}'),
    (2, 'b', 'ONLINE', 'LOW', '{TIME}'),
    (3, 'c', 'OFFLINE', 'LOW', '{TIME}'),
    (4, 'd', 'ONLINE', 'HIGH', '{TIME}');
"""

FIRST_VERSION = f"""
CREATE TABLE alerts (
    id              INTEGER PRIMARY KEY,
    intersection_id INTEGER NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('ACTIVE', 'ACKNOWLEDGED')),
    created_at      TEXT NOT NULL,
    acknowledged_at TEXT,
    CHECK ((status = 'ACKNOWLEDGED') = (acknowledged_at IS NOT NULL))
) STRICT;
CREATE UNIQUE INDEX one_active_alert_per_intersection
ON alerts (intersection_id) WHERE status = 'ACTIVE';
INSERT INTO alerts VALUES
    (1, 1, 'ACKNOWLEDGED', '{TIME}', '{TIME}'),
    (2, 1, 'ACKNOWLEDGED', '{TIME}', '{TIME}'),
    (3, 2, 'ACKNOWLEDGED', '{TIME}', '{TIME}'),
    (4, 2, 'ACTIVE', '{TIME}', NULL);
"""

SECOND_VERSION = (
    FIRST_VERSION
    + """
ALTER TABLE alerts ADD COLUMN traffic_high INTEGER NOT NULL DEFAULT 0
CHECK (traffic_high IN (0, 1));
UPDATE alerts SET traffic_high = 1 WHERE id = 2;
"""
)


@pytest.mark.parametrize("old_schema", [FIRST_VERSION, SECOND_VERSION])
def test_old_database_is_upgraded_and_lists_current_problems(db_path, old_schema):
    with closing(connect(db_path)) as connection:
        connection.executescript(INTERSECTIONS + old_schema)

    Container(db_path).initialize_database()
    Container(db_path).initialize_database()

    with closing(connect(db_path)) as connection:
        alerts = SqliteAlertRepository(connection).list_active()
        total = connection.execute("SELECT count(*) FROM alerts").fetchone()[0]
    listed = {(alert.intersection_id, alert.kind, alert.status) for alert in alerts}
    assert listed == {
        (1, AlertKind.HIGH_TRAFFIC, "ACKNOWLEDGED"),
        (2, AlertKind.HIGH_TRAFFIC, "ACTIVE"),
        (3, AlertKind.OFFLINE, "ACTIVE"),
        (4, AlertKind.HIGH_TRAFFIC, "ACTIVE"),
    }
    assert total == 6
