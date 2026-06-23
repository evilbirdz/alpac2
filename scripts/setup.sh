#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."

echo "[*] Creating Python venv..."
python3 -m venv venv
source venv/bin/activate

echo "[*] Installing server dependencies..."
pip install -q -r server/requirements.txt

echo "[+] Setup complete."
echo "    Start server: source venv/bin/activate && uvicorn server.main:app --host 0.0.0.0 --port 8080 --reload"
echo "    Run implant:  python3 implants/linux/implant.py http://<SERVER_IP>:8080"
