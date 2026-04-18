#!/bin/bash

echo "========================================"
echo "   PQBank Quick Start"
echo "========================================"
echo

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python3 is not installed"
    echo "Please install Python 3.8+ and try again"
    exit 1
fi

# Start Backend Server
echo "[1/3] Starting Backend Server..."
echo "URL: http://127.0.0.1:8000"
echo "Press Ctrl+C to stop the server"
echo

cd "$(dirname "$0")"
# Start server in background
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 &
SERVER_PID=$!

# Wait for server to start
sleep 3

# Open Browser to Main Dashboard
echo "[2/3] Opening Sender Dashboard..."
if command -v xdg-open &> /dev/null; then
    xdg-open http://127.0.0.1:8000/sender.html
elif command -v open &> /dev/null; then
    open http://127.0.0.1:8000/sender.html
else
    echo "Please open: http://127.0.0.1:8000/sender.html"
fi

# Instructions
echo
echo "[3/3] Quick Instructions:"
echo "  - Server running at: http://127.0.0.1:8000"
echo "  - ML Training: python3 train_rf_optimized.py"
echo "  - Contract Deploy: http://127.0.0.1:8000/deploy.html"
echo "  - Analysis Page: http://127.0.0.1:8000/analysis.html"
echo
echo "Press any key to open the full QUICKSTART guide..."
read -n 1
if command -v xdg-open &> /dev/null; then
    xdg-open QUICKSTART.md
elif command -v open &> /dev/null; then
    open QUICKSTART.md
fi

echo
echo "========================================"
echo "   PQBank is running!"
echo "========================================"

# Keep script running
wait $SERVER_PID
