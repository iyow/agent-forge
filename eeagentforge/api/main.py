"""FastAPI application instance — Phase 6 entry point.

Lifespan pattern per D-13 from 06-CONTEXT.md (NOT deprecated @app.on_event).
CORS per D-16: allow_origins=["*"] for development.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from eeagentforge.api.routers.agents import router as agents_router
from eeagentforge.api.routers.groups import router as groups_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: scan agents directory + warm checkpointer (D-13) + create sessions table."""
    from eeagentforge.factory import registry, get_checkpointer
    from eeagentforge.factory.sessions import ensure_sessions_table
    from eeagentforge.api.settings import settings
    registry.scan_dir(settings.agents_dir)
    await get_checkpointer()                  # sets checkpointer._conn first
    # Import _conn AFTER get_checkpointer() so it is not None (Pitfall 3 from 07-RESEARCH.md)
    from eeagentforge.factory.checkpointer import _conn as conn
    await ensure_sessions_table(conn)
    yield
    # Shutdown: no cleanup needed — checkpointer held for process lifetime


app = FastAPI(
    title="eeAgentForge API",
    version="0.1.0",
    description="Universal agent factory framework — REST API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(agents_router)
app.include_router(groups_router)

# MUST BE LAST — StaticFiles catch-all shadows all routes registered after it.
# Guard: API works without built frontend (CI, development without npm build).
_frontend_dist = Path(__file__).parent.parent.parent / "frontend" / "dist"
if _frontend_dist.exists():
    app.mount(
        "/",
        StaticFiles(directory=str(_frontend_dist), html=True),
        name="static",
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("eeagentforge.api.main:app", host="0.0.0.0", port=8000, reload=True)
