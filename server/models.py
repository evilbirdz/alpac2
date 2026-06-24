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
    tab_id: str = "main"


class TaskResultRequest(BaseModel):
    task_id: str
    output: Optional[str] = None
    error: Optional[str] = None
    status: str = "completed"
    new_cwd: Optional[str] = None


class BuildRequest(BaseModel):
    target_os: str        # "linux" | "windows"
    arch: str             # "amd64" | "arm64" | "386"
    c2_url: str
    api_key: str = "CTF_API_KEY_2024"
