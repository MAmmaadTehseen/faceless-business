#!/bin/bash
# Restart the capacity retry loop with the given interval (seconds).
cd "$(dirname "$0")/.."
for p in $(pgrep -f "venv-oci/bin/python oracle/launch.py"); do [ "$p" != "$$" ] && kill "$p" 2>/dev/null; done
sleep 1
nohup .venv-oci/bin/python oracle/launch.py --interval "${1:-120}" >> oracle/launch.log 2>&1 &
disown
sleep 5
pgrep -fa "venv-oci/bin/python oracle/launch.py" | awk '{print "running pid " $1 " interval " $NF}'
