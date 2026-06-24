from fastapi import APIRouter, HTTPException
from datetime import datetime, timezone

from ..database import get_db, dict_from_row
from ..models import TaskResultRequest
from ..ws_manager import manager

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.get("")
def list_tasks(session_id: str | None = None, status: str | None = None):
    db = get_db()
    query = "SELECT * FROM tasks WHERE 1=1"
    params = []
    if session_id:
        query += " AND session_id = ?"
        params.append(session_id)
    if status:
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY sent_at DESC LIMIT 200"
    rows = db.execute(query, params).fetchall()
    db.close()
    return [dict_from_row(r) for r in rows]


@router.get("/{task_id}")
def get_task(task_id: str):
    db = get_db()
    row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    db.close()
    if not row:
        raise HTTPException(404, "Task not found")
    return dict_from_row(row)


@router.post("/result")
async def report_result(req: TaskResultRequest):
    db = get_db()
    row = db.execute(
        "SELECT * FROM tasks WHERE id = ?", (req.task_id,)
    ).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, "Task not found")

    task = dict_from_row(row)
    now = _now()
    executed_at = task.get("executed_at") or now

    db.execute(
        """UPDATE tasks
           SET status = ?, output = ?, error = ?,
               executed_at = ?, completed_at = ?, result_cwd = ?
           WHERE id = ?""",
        (req.status, req.output, req.error, executed_at, now,
         req.new_cwd or "", req.task_id),
    )

    # Persist new CWD so the next command from the same tab starts there
    if req.new_cwd:
        db.execute(
            """INSERT OR REPLACE INTO tab_states (session_id, tab_id, cwd)
               VALUES (?, ?, ?)""",
            (task["session_id"], task.get("tab_id", "main"), req.new_cwd),
        )

    db.commit()
    updated = dict_from_row(
        db.execute("SELECT * FROM tasks WHERE id = ?", (req.task_id,)).fetchone()
    )
    db.close()

    await manager.broadcast("task_update", updated)
    return updated


@router.get("/{task_id}/status")
def get_task_status(task_id: str):
    db = get_db()
    row = db.execute("SELECT status FROM tasks WHERE id = ?", (task_id,)).fetchone()
    db.close()
    if not row:
        raise HTTPException(404, "Task not found")
    return {"status": row["status"]}


@router.post("/{task_id}/cancel")
async def cancel_task(task_id: str):
    db = get_db()
    row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if not row:
        db.close()
        raise HTTPException(404, "Task not found")
    task = dict_from_row(row)
    if task["status"] not in ("pending", "in_progress"):
        db.close()
        raise HTTPException(400, f"Cannot cancel task with status '{task['status']}'")
    db.execute(
        "UPDATE tasks SET status = 'cancelled', completed_at = ? WHERE id = ?",
        (_now(), task_id),
    )
    db.commit()
    updated = dict_from_row(
        db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    )
    db.close()
    await manager.broadcast("task_update", updated)
    return updated


@router.post("/{task_id}/start")
async def mark_in_progress(task_id: str):
    db = get_db()
    now = _now()
    db.execute(
        "UPDATE tasks SET status = 'in_progress', executed_at = ? WHERE id = ?",
        (now, task_id),
    )
    db.commit()
    row = dict_from_row(
        db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    )
    db.close()
    await manager.broadcast("task_update", row)
    return row
