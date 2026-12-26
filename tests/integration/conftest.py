import pytest

from smart_junctions.intersections.adapters.sqlite import create_schema
from smart_junctions.shared.database import connect


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test.db"


@pytest.fixture
def connection(db_path):
    connection = connect(db_path)
    create_schema(connection)
    yield connection
    connection.close()
