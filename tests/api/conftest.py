import time
from threading import Thread

import pytest
import uvicorn
from fastapi.testclient import TestClient

from smart_junctions.main import create_app
from smart_junctions.simulator.__main__ import ApiClient


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "api.db"


@pytest.fixture
def client(db_path):
    with TestClient(create_app(db_path)) as client:
        yield client


@pytest.fixture
def api(db_path):
    """A client for a real server, for tests that need real HTTP."""
    config = uvicorn.Config(
        create_app(db_path),
        port=0,
        log_level="warning",
        timeout_graceful_shutdown=1,
    )
    server = uvicorn.Server(config)
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert thread.is_alive() and time.monotonic() < deadline, "server did not start"
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield ApiClient(f"http://127.0.0.1:{port}")
    server.should_exit = True
    thread.join(timeout=10)
