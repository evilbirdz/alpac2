from pydantic import BaseModel
from typing import Optional


class RegisterRequest(BaseModel):
    hostname: str
    os: str
    user: str
    architecture: str = "unknown"
    pivot_id: Optional[str] = None


class HeartbeatRequest(BaseModel):
    session_id: str


class CommandRequest(BaseModel):
    command: str


class TaskResultRequest(BaseModel):
    task_id: str
    output: Optional[str] = None
    error: Optional[str] = None
    status: str = "completed"
