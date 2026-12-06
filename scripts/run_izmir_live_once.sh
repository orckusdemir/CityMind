#!/usr/bin/env bash

set -euo pipefail
umask 077

if [[ $# -ne 1 ]]; then
    echo "Usage: $0 YYYY-MM-DD"
    exit 1
fi

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

STATE_DIR="$HOME/.local/state/citymind"
mkdir -p "$STATE_DIR"
chmod 700 "$STATE_DIR"

STATE_FILE="$STATE_DIR/izmir-last-attempt"
LOCK_FILE="$STATE_DIR/izmir-live.lock"

exec 9>"$LOCK_FILE"

if ! flock -n 9; then
    echo "BLOCK: Another verification is running"
    exit 1
fi

NOW="$(date +%s)"
MIN_INTERVAL=7200

if [[ -f "$STATE_FILE" ]]; then

    LAST="$(cat "$STATE_FILE")"

    if [[ ! "$LAST" =~ ^[0-9]{1,12}$ ]]; then
        echo "BLOCK: Invalid cooldown state"
        exit 1
    fi

    LAST=$((10#$LAST))
    ELAPSED=$((NOW - LAST))

    if (( ELAPSED < MIN_INTERVAL )); then
        echo "BLOCK: Minimum 120-minute interval not reached"
        exit 1
    fi
fi

if [[ ! -x .venv/bin/python ]]; then
    echo "BLOCK: Virtual environment unavailable"
    exit 1
fi

TEMP_STATE="$(mktemp "$STATE_DIR/.attempt.XXXXXX")"
printf '%s\n' "$NOW" > "$TEMP_STATE"
mv -f "$TEMP_STATE" "$STATE_FILE"

echo "PASS: Local cooldown gate"
echo "Starting one controlled Izmir API attempt"

timeout --signal=TERM --kill-after=2s 30s \
    env PYTHONPATH=src \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    HF_DATASETS_OFFLINE=1 \
    ANONYMIZED_TELEMETRY=False \
    HF_HUB_DISABLE_TELEMETRY=1 \
    .venv/bin/python -W error \
    scripts/verify_izmir_ingestion.py \
    --date "$1" \
    --live
