#!/usr/bin/env bash
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
nohup "$DIR/venv/bin/python3" "$DIR/main.py" >/dev/null 2>&1 &
disown
