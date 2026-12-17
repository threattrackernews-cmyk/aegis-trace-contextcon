#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
[ -f data/events_2000.json ] || python3 dataset_generator.py
[ -f data/benchmark_results.json ] || python3 agent_swarm.py
echo "Starting AegisTrace ContextCon Dashboard at http://127.0.0.1:8765 ..."
python3 dashboard.py
