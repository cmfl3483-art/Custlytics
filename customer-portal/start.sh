#!/bin/bash
# 客户标签筛选系统 - 启动脚本
# Usage: ./start.sh [dev|prod]

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# Use project venv
VENV_PYTHON="../.venv/bin/python3"

echo "=== 客户标签筛选系统 ==="

if [ "$1" = "dev" ]; then
    # Dev mode: start backend + frontend separately
    echo "Starting in DEV mode..."

    # Start backend
    cd backend
    $VENV_PYTHON -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload &
    BACKEND_PID=$!
    echo "Backend started (PID: $BACKEND_PID) on http://localhost:8000"

    # Start frontend
    cd ../frontend
    npx vite --host &
    FRONTEND_PID=$!
    echo "Frontend started (PID: $FRONTEND_PID) on http://localhost:5173"

    echo ""
    echo "Open http://localhost:5173 in your browser"
    echo "Press Ctrl+C to stop both servers"

    trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT
    wait
else
    # Prod mode: single service (backend serves frontend static files)
    echo "Starting in PROD mode..."
    echo "Building frontend..."
    cd frontend
    npx vite build
    cd ..

    echo "Starting backend..."
    cd backend
    $VENV_PYTHON -m uvicorn main:app --host 0.0.0.0 --port 8000
fi
