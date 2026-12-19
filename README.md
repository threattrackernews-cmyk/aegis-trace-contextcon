# AegisTrace — Multi-Agent Account Takeover Defense on Meko Context Engine
**ContextCon Submission (Challenge 03: Agentic Fraud Detection — "Remember the Attacker" & Challenge 08: Token Efficiency)**

AegisTrace coordinates **4 specialized autonomous security agents** (**Login Sentinel**, **Device Fingerprinter**, **Support Channel**, and **Payment Guard**) over **Meko Context Engine (YugabyteDB)** so fragmented intrusion signals across isolated channels are correlated in real time — stopping multi-stage Account Takeover (ATO) rings **3.67+ stages early** (and up to **3.92 stages early** with cross-session subnet recall) while cutting context token usage by **91.1%**.

---

## Architecture & Meko Integration

```text
Login Sentinel ──────┐                     ┌──► aegistrace-raw-signals (Raw Telemetry)
Device Fingerprinter ├─► Meko MCP Client ──┤
Support Channel ─────┤   (JSON-RPC/SSE)    └──► aegistrace-confirmed-patterns (Verified Subnets
Payment Guard ───────┘                           + Explainable Decision Traces + Token Metrics)
```

- **Separate Governed Datapacks:** Raw channel signals write to `aegistrace-raw-signals` while verified attacker patterns, subnet intelligence, and decision traces write to `aegistrace-confirmed-patterns`.
- **Zero-Config Workspace Bootstrap:** Judges only need `MEKO_API_KEY` in `.env` — on first run, `MekoMCPClient.ensure_workspace()` automatically discovers or creates the conversation and both governed datapacks via live Meko MCP (`conversation_create`, `datapack_list`, `datapack_create`).
- **Live MCP Tools Used:** `conversation_create`, `datapack_list`, `datapack_create`, `memory_add`, `context_search`, `conversation_add_message`, and `track_token_usage`.
- **Zero External Dependencies:** Pure Python 3 standard library (`http.server`, `urllib.request`, `json`) — works from any clone/unzip directory on Linux, macOS, and Windows.

---

## Benchmark Results (2,000-Event Multi-Channel Dataset, 12 Planted ATO Rings)

| Metric | Baseline (Siloed Agents) | AegisTrace + Meko Swarm | Impact |
| :--- | :---: | :---: | :---: |
| **Takeovers Stopped Before Drain** | 0 / 12 (0%) | **12 / 12 (100%)** | **+100% Early Prevention** |
| **Avg Stages Caught Early** | 0.0 stages | **3.67–3.92 stages early** | Blocked at Stage 1–2 of 5 |
| **False Positives (1,940 Benign Events)** | 0 | **0** | Zero Customer Friction |
| **Prevented Fraud Loss** | $0 | **$58,200** | 12 × $4,850 Drains Blocked |
| **Total Context Tokens Consumed** | 111,000 | **9,900** | **91.1% Token Savings** |

---

## 1-Command Quickstart for Judges (Linux, macOS & Windows)
1. Copy `.env.example` to `.env` and set your `MEKO_API_KEY` from [Meko Cloud](https://mekodata.ai) (no manual datapack/conversation IDs needed — auto-bootstrapped on first run!).
2. Run `./run.sh` (Linux/macOS) or double-click `run.bat` (Windows).
3. Open `http://127.0.0.1:8765` to:
   - Click **Launch 2,000-Event Attack Simulation** to run Baseline vs. Meko Collective Memory Swarm live.
   - Click **Search Meko Memory** to query live `context_search` memories from YugabyteDB.
   - Ingest a custom live event via API:
     ```bash
     curl -X POST http://127.0.0.1:8765/api/ingest \
       -H "Content-Type: application/json" \
       -d '{"channel":"login","user_id":"usr_demo","ip":"185.220.101.42","detail":"Credential stuffing probe"}'
     ```
4. Run the automated verification suite anytime:
   ```bash
   python3 test_aegistrace.py
   ```
