#!/bin/sh
set -eu
cd "$(dirname "$0")"
export HF_HUB_OFFLINE=1
exec .venv/bin/python -m uvicorn app:app --host 0.0.0.0 --port 8765
