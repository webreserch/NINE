#!/bin/sh
# sandbox/examples/external_write.sh
# Usage: ./external_write.sh <port> "REPLACE 02 hello"
PORT="$1"
shift
CMD="$@"
# send command to sandbox writer port (no response expected)
printf "%s\n" "$CMD" | nc 127.0.0.1 "$PORT"
