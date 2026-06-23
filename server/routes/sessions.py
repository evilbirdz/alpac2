from fastapi import APIRouter, HTTPException, Request
from datetime import datetime, timezone
import uuid

from ..database import get_db, dict_from_row
from ..models import RegisterRequest, HeartbeatRequest, CommandRequest
from ..ws_manager import manager

router = APIRouter(prefix="/sessions", tags=["sessions"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.get("")
def list_sessions():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM sessions ORDER BY last_heartbeat DESC"
    ).fetchall()
    db.close()
    return [dict_from_row(r) for r in rows]


@router.get("/{session_id}")
def get_session(session_id: str):
    db = get_db()
    row = db.execute(
        "SELECT * FROM sessions WHERE id = ?", (session_id,)
    ).fetchone()
    db.close()
    if not row:
        raise HTTPException(404, "Session not found")
    return dict_from_row(row)


@router.post("/register")
async def register_session(req: RegisterRequest, request: Request):
    session_id = str(uuid.uuid4())
    now = _now()
    client_ip = request.client.host if request.client else "unknown"

    db = get_db()
    db.execute(
        """INSERT INTO sessions (id, hostname, os, user, ip, architecture,
           connected_at, last_heartbeat, status, pivot_id)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'online', ?)""",
        (session_id, req.hostname, req.os, req.user, client_ip,
         req.architecture, now, now, req.pivot_id),
    )
    db.commit()
    row = db.execute(
        "SELECT * FROM sessions WHERE id = ?", (session_id,)
    ).fetchone()
    db.close()

    session = dict_from_row(row)
    await manager.broadcast("session_new", session)
    return {"session_id": session_id, "status": "registered"}


@router.post("/{session_id}/heartbeat")
async def heartbeat(session_id: str, request: Request):
    db = get_db()
    row = db.execute(
        "SELECT id FROM sessions WHERE id = ?", (session_id,)
    ).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, "Session not found")

    now = _now()
    db.execute(
        "UPDATE sessions SET last_heartbeat = ?, status = 'online' WHERE id = ?",
        (now, session_id),
    )
    db.commit()
    db.close()

    await manager.broadcast("session_heartbeat", {"session_id": session_id, "ts": now})
    return {"status": "ok"}


@router.get("/{session_id}/tasks")
def get_pending_tasks(session_id: str):
    db = get_db()
    rows = db.execute(
        """SELECT * FROM tasks WHERE session_id = ? AND status = 'pending'
           ORDER BY sent_at ASC""",
        (session_id,),
    ).fetchall()
    db.close()
    return [dict_from_row(r) for r in rows]


@router.post("/{session_id}/command")
async def send_command(session_id: str, req: CommandRequest):
    db = get_db()
    row = db.execute(
        "SELECT id FROM sessions WHERE id = ?", (session_id,)
    ).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, "Session not found")

    import uuid as _uuid
    task_id = str(_uuid.uuid4())
    now = _now()

    db.execute(
        """INSERT INTO tasks (id, session_id, command, status, sent_at)
           VALUES (?, ?, ?, 'pending', ?)""",
        (task_id, session_id, req.command, now),
    )
    db.commit()
    t_row = db.execute(
        "SELECT * FROM tasks WHERE id = ?", (task_id,)
    ).fetchone()
    db.close()

    task = dict_from_row(t_row)
    await manager.broadcast("task_new", task)
    return task


@router.get("/{session_id}/history")
def get_task_history(session_id: str):
    db = get_db()
    rows = db.execute(
        "SELECT * FROM tasks WHERE session_id = ? ORDER BY sent_at DESC LIMIT 100",
        (session_id,),
    ).fetchall()
    db.close()
    return [dict_from_row(r) for r in rows]
