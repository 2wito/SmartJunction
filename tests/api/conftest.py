import pytest
from fastapi.testclient import TestClient

from smart_junctions.main import create_app


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "api.db"


@pytest.fixture
def client(db_path):
    with TestClient(create_app(db_path)) as client:
        yield client
