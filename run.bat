@echo off
cd /d "%~dp0"
if not exist data\events_2000.json python dataset_generator.py
if not exist data\benchmark_results.json python agent_swarm.py
echo Starting AegisTrace ContextCon Dashboard at http://127.0.0.1:8765 ...
python dashboard.py
pause
