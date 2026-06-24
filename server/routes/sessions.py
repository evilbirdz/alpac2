from fastapi import APIRouter, HTTPException, Request
from datetime import datetime, timezone
import uuid

from typing import Optional
from pydantic import BaseModel

from ..database import get_db, dict_from_row
from ..models import RegisterRequest, HeartbeatRequest, CommandRequest
from ..ws_manager import manager


class SetPivotRequest(BaseModel):
    pivot_id: Optional[str] = None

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

    # Get current CWD for this tab (so implant can prefix cd)
    cwd_row = db.execute(
        "SELECT cwd FROM tab_states WHERE session_id = ? AND tab_id = ?",
        (session_id, req.tab_id),
    ).fetchone()
    cwd = cwd_row["cwd"] if cwd_row else ""

    db.execute(
        """INSERT INTO tasks (id, session_id, command, status, sent_at, tab_id, cwd)
           VALUES (?, ?, ?, 'pending', ?, ?, ?)""",
        (task_id, session_id, req.command, now, req.tab_id, cwd),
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


@router.delete("/{session_id}")
async def delete_session(session_id: str):
    db = get_db()
    db.execute("DELETE FROM tasks WHERE session_id = ?", (session_id,))
    db.execute("DELETE FROM tab_states WHERE session_id = ?", (session_id,))
    db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
    db.commit()
    db.close()
    await manager.broadcast("session_deleted", {"session_id": session_id})
    return {"status": "deleted"}


@router.post("/{session_id}/set-pivot")
async def set_pivot(session_id: str, req: SetPivotRequest):
    db = get_db()
    row = db.execute("SELECT status FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, "Session not found")
    new_status = "pivoted" if req.pivot_id else dict_from_row(row)["status"]
    db.execute(
        "UPDATE sessions SET pivot_id = ?, status = ? WHERE id = ?",
        (req.pivot_id, new_status, session_id),
    )
    db.commit()
    updated = dict_from_row(
        db.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    )
    db.close()
    await manager.broadcast("session_update", updated)
    return updated
