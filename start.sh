#!/bin/bash
# Starts Jarvis with voice, and starts him again when he crashes. "Running already" (code 3) and a normal end (code 0) stop it.
cd "$(dirname "$0")" || exit 1
mkdir -p state
( until /usr/bin/python3 tray.py >> state/tray.log 2>&1; do sleep 5; done ) &
amixer -c 1 sset Capture 15 >/dev/null 2>&1   # the microphone: a restart of the computer sets it to its loudest, and then it crackles
crashes=0
while true; do
    began=$(date +%s)
    .venv/bin/python -u jarvis.py >> state/jarvis.log 2>&1
    code=$?
    if [ "$code" -eq 0 ] || [ "$code" -eq 3 ]; then exit "$code"; fi
    echo "stopped with code $code at $(date -Is)" >> state/jarvis.log
    [ $(( $(date +%s) - began )) -gt 600 ] && crashes=0
    crashes=$((crashes + 1))
    if [ "$crashes" -ge 5 ]; then sleep 300; else sleep 5; fi
done
