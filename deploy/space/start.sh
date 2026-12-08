#!/usr/bin/env bash
# Runs inside each browser terminal session. Keys: ? help, q quit (then Enter reopens).
export TERM=xterm-256color
clear
while true; do
  factory tui --out /app/demo_run
  printf '\n\n  Dashboard closed. Press Enter to reopen it... '
  read -r _ || exit 0
done
