import json
from pathlib import Path

_CONFIG_PATH = Path(__file__).parent.parent / "config.json"
_DEFAULTS = {
    "public_ip": "",
    "port": 8080,
    "api_key": "CTF_API_KEY_2024",
    "admin_password": "CHANGE_THIS_PASSWORD",
}


def load() -> dict:
    cfg = _DEFAULTS.copy()
    if _CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(_CONFIG_PATH.read_text()))
        except Exception as e:
            print(f"[!] config.json parse error: {e}")
    return cfg


def c2_url(cfg: dict | None = None) -> str:
    c = cfg or load()
    ip = c.get("public_ip", "")
    if not ip or ip == "YOUR_SERVER_IP_HERE":
        return ""
    return f"http://{ip}:{c.get('port', 8080)}"
