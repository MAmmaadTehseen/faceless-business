#!/bin/bash
# Runs heavy local jobs one after another; each logs to logs/queue/. A failed job doesn't stop the queue.
cd /home/ammaad/Documents/faceless-business

run() { echo "=== $1 start $(date)" >> /home/ammaad/Documents/faceless-business/logs/queue/queue.log; shift_name=$1; shift; "$@" > "/home/ammaad/Documents/faceless-business/logs/queue/$shift_name.log" 2>&1; echo "=== $shift_name exit $? $(date)" >> /home/ammaad/Documents/faceless-business/logs/queue/queue.log; }
run futurework .venv/bin/python -m pipeline.run_all --resume futurework-2026-11-25-two-billion-logins-leaked-the-infosteale --rebuild --publish --now
run tradewinds .venv/bin/python -m pipeline.run_all --resume tradewinds-2026-11-25-uk-energy-bills-up-26-percent-tracing-a --rebuild --publish --now
cd experiments/clone
run face ./run.sh face --face input/face.mp4 --audio results/narration.wav --roi 254,690,503,503 --out results/presenter.mp4 --batch 8
run compose ./run.sh compose --presenter results/presenter.mp4 --audio results/narration.wav --srt results/narration.srt --out results/sample_60s.mp4 --layout hybrid
echo "=== all done $(date)" >> /home/ammaad/Documents/faceless-business/logs/queue/queue.log
