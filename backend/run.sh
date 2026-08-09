#!/bin/bash

# Navigate to backend directory location
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

echo "========================================================="
echo "   Trekking Management Application (TMA V2) Startup     "
echo "========================================================="

# 1. Kill any existing instance running on port 5000
echo "[*] Cleaning up any existing Flask processes on port 5000..."
fuser -k 5000/tcp > /dev/null 2>&1 || true
pkill -f "app.py" > /dev/null 2>&1 || true
sleep 1

# 2. Check & Start Redis Server if needed
if ! redis-cli ping > /dev/null 2>&1; then
    echo "[!] Redis server is not running. Launching redis-server..."
    redis-server --daemonize yes
fi
echo "[✓] Redis service active on localhost:6379"

# 3. Configure Python Path
export PYTHONPATH="$SCRIPT_DIR"

# 4. Initialize SQLite Database & Initial Data Seeding
echo "[*] Initializing SQLite database schema and seeding demo users..."
python3 -c "
import sys
sys.path.append('$SCRIPT_DIR')
from app import app, init_db
init_db()
"

# 5. Launch Celery Worker Background Process
echo "[*] Launching Celery background worker..."
python3 -m celery -A cel_tasks.celery_app worker --loglevel=info --detach -f celery_worker.log > /dev/null 2>&1 || true

# 6. Start Flask Server in background persistent mode
echo "[*] Starting Flask Application Server in background..."
nohup python3 app.py > flask_server.log 2>&1 &
sleep 2

# 7. Health Check
if curl -s http://127.0.0.1:5000 > /dev/null; then
    echo "========================================================="
    echo "[✓] SERVER ONLINE! Access Trekking App at:"
    echo "     http://127.0.0.1:5000"
    echo "     http://localhost:5000"
    echo "========================================================="
else
    echo "[!] Server start error. Displaying log snippet:"
    tail -n 20 flask_server.log
fi
