#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
PORT="${1:-7860}"
echo "Starting Mukhrij Studio on http://127.0.0.1:${PORT} ..."
python3 server.py "${PORT}"
