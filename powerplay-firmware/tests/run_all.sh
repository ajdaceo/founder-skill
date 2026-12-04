#!/bin/sh
# Run every automated test. PP_STOCK_BIN enables the emulated suite.
set -e
cd "$(dirname "$0")/.."
python3 tests/test_looks.py
if [ -n "$PP_STOCK_BIN" ]; then
    python3 tools/ppfw.py verify "$PP_STOCK_BIN"
    python3 tests/test_roundtrip.py
    python3 tests/test_emu.py
else
    echo "PP_STOCK_BIN not set: emulated tests skipped"
fi
