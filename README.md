# AegisTrace — Multi-Agent Account Takeover Defense on Meko Context Engine
**ContextCon Submission (Challenge 03: Agentic Fraud Detection — "Remember the Attacker" & Challenge 08: Token Efficiency)**

AegisTrace coordinates **4 specialized autonomous security agents** (**Login Sentinel**, **Device Fingerprinter**, **Support Channel**, and **Payment Guard**) over **Meko Context Engine (YugabyteDB)** so fragmented intrusion signals across isolated channels are correlated in real time—stopping multi-stage Account Takeover (ATO) rings **3.67 stages early** while cutting context token usage by **91.1%**.

## Architecture & Meko Integration
* **Separate Governed Datapacks:** Raw channel signals write to `aegistrace-raw-signals` while verified attacker patterns, subnet intelligence, and decision traces write to `aegistrace-confirmed-patterns`.
* **Live MCP Tools Used:** `conversation_create`, `datapack_list`, `memory_add`, `context_search`, `conversation_add_message`, and `track_token_usage`.
* **Zero External Dependencies:** Pure Python 3 standard library (`http.server`, `urllib.request`, `json`) — runs natively on Linux, macOS, and Windows.

## Benchmark Results (2,000-Event Multi-Channel Dataset, 12 Planted ATO Rings)

| Metric | Baseline (Siloed Agents) | AegisTrace + Meko Swarm | Impact |
| :--- | :---: | :---: | :---: |
| **Takeovers Stopped Before Drain** | 0 / 12 (0%) | **12 / 12 (100%)** | **+100% Early Prevention** |
| **Avg Stages Caught Early** | 0.0 stages | **3.67 stages early** | Blocked at Stage 2 of 5 |
| **False Positives (1,940 Benign Events)** | 0 | **0** | Zero Customer Friction |
| **Total Context Tokens Consumed** | 111,000 | **9,900** | **91.1% Token Savings** |

## 1-Command Quickstart (Linux, macOS & Windows)
1. Copy `.env.example` to `.env` and add your `MEKO_API_KEY` from [Meko Cloud](https://mekodata.ai).
2. Run `./run.sh` (Linux/macOS) or double-click `run.bat` (Windows).
3. Open `http://127.0.0.1:8765` to run live simulations, query `context_search`, and inspect explainable decision traces.
