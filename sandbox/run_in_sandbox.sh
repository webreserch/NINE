#!/bin/sh
# Helper to compile and run the Java Sandbox launcher.
# Usage:
#   sandbox/run_in_sandbox.sh --python ../src/python --script demo/sgi/gl/kites.py --timeout 20

set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BUILD_DIR="$ROOT_DIR/sandbox/build"
mkdir -p "$BUILD_DIR"

javac -d "$BUILD_DIR" "$ROOT_DIR/sandbox/Sandbox.java"

# Forward all args to the launcher
java -cp "$BUILD_DIR" Sandbox "$@"
