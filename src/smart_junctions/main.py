import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from smart_junctions.alerts.adapters import api as alerts_api
from smart_junctions.bootstrap import Container
from smart_junctions.event_log.adapters import api as event_log_api
from smart_junctions.intersections.adapters import api as intersections_api
from smart_junctions.shared.database import is_busy
from smart_junctions.web.events import add_events
from smart_junctions.web.routes import add_page

DEFAULT_DB_PATH = Path("smart_junctions.db")


def create_app(db_path: Path = DEFAULT_DB_PATH) -> FastAPI:
    container = Container(db_path)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        container.initialize_database()
        yield

    app = FastAPI(title="Smart Junctions", lifespan=lifespan)
    app.include_router(intersections_api.create_router(container.intersection_service))
    app.include_router(alerts_api.create_router(container.alert_service))
    app.include_router(event_log_api.create_router(container.event_log_service))
    add_events(app, container.changes)
    add_page(app)

    @app.exception_handler(sqlite3.OperationalError)
    def database_error(_: Request, error: sqlite3.OperationalError) -> JSONResponse:
        if not is_busy(error):
            raise error
        return JSONResponse({"detail": "Database is busy, try again"}, 503)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
