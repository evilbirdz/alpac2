import asyncio
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .database import init_db, get_db
from .ws_manager import manager
from .routes.sessions import router as sessions_router
from .routes.tasks import router as tasks_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

DASHBOARD_DIR = Path(__file__).parent.parent / "dashboard"
HEARTBEAT_TIMEOUT = 60  # seconds


app = FastAPI(title="AlpaC2", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(sessions_router, prefix="/api")
app.include_router(tasks_router, prefix="/api")


@app.get("/api/stats")
def stats():
    db = get_db()
    total = db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    online = db.execute(
        "SELECT COUNT(*) FROM sessions WHERE status = 'online'"
    ).fetchone()[0]
    pending_tasks = db.execute(
        "SELECT COUNT(*) FROM tasks WHERE status = 'pending'"
    ).fetchone()[0]
    db.close()
    return {"total_sessions": total, "online_sessions": online, "pending_tasks": pending_tasks}


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    log.info("Dashboard client connected. Total: %d", manager.count)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        log.info("Dashboard client disconnected. Total: %d", manager.count)


@app.get("/")
async def dashboard():
    index = DASHBOARD_DIR / "index.html"
    return FileResponse(str(index))


@app.on_event("startup")
async def startup_event():
    init_db()
    asyncio.create_task(_heartbeat_watchdog())
    log.info("C2 server started")


async def _heartbeat_watchdog():
    while True:
        await asyncio.sleep(30)
        cutoff = (datetime.now(timezone.utc) - timedelta(seconds=HEARTBEAT_TIMEOUT)).isoformat()
        db = get_db()
        stale = db.execute(
            """SELECT id FROM sessions
               WHERE status = 'online' AND last_heartbeat < ?""",
            (cutoff,),
        ).fetchall()
        for row in stale:
            sid = row["id"]
            db.execute(
                "UPDATE sessions SET status = 'offline' WHERE id = ?", (sid,)
            )
            log.info("Session %s marked offline (heartbeat timeout)", sid)
            asyncio.create_task(
                manager.broadcast("session_offline", {"session_id": sid})
            )
        if stale:
            db.commit()
        db.close()
