#!/bin/sh
# Starts the installed app without a screen and checks that it keeps running and answers a second start.
set -eu
export QT_QPA_PLATFORM=offscreen XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-$(mktemp -d)}"
log=$(mktemp)
keytrid --version
keytrid >"$log" 2>&1 &
pid=$!
i=0
while [ ! -S "$XDG_RUNTIME_DIR/keytrid.sock" ] && [ $i -lt 40 ]; do sleep 0.5; i=$((i + 1)); done
sleep 2
timeout 10 keytrid
kill -0 $pid || { cat "$log"; echo "Keytrid has stopped"; exit 1; }
kill -TERM $pid
wait $pid
if grep -E "Traceback|Error" "$log"; then cat "$log"; exit 1; fi
echo "Start and stop work"
