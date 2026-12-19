#!/usr/bin/env python3
import json, random
from pathlib import Path

def generate_dataset(seed: int = 2026) -> dict:
    rng = random.Random(seed)
    events = []
    users = [f"usr_{1000 + i}" for i in range(180)]
    normal_ips = [f"73.14.{rng.randint(1,254)}.{rng.randint(1,254)}" for _ in range(180)]
    normal_devs = [f"dev_known_{1000 + i}" for i in range(180)]

    # 1. Generate 1,940 normal multi-channel events (login, device, support, transaction)
    for idx in range(1940):
        u_idx = rng.randrange(len(users))
        uid = users[u_idx]
        ch = rng.choices(["login", "device", "transaction", "support"], weights=[40, 20, 30, 10])[0]
        ev = {
            "event_id": f"evt_{idx:04d}",
            "step": idx,
            "channel": ch,
            "user_id": uid,
            "ip": normal_ips[u_idx],
            "device_id": normal_devs[u_idx],
            "geo": "US-KS",
            "is_attack": False,
            "attack_ring": None,
        }
        if ch == "login":
            ev["detail"] = "Successful OAuth/password login from recognized home ASN"
        elif ch == "device":
            ev["detail"] = "Routine TLS session refresh on enrolled workstation/mobile"
        elif ch == "transaction":
            ev["amount"] = round(rng.uniform(12.0, 240.0), 2)
            ev["detail"] = f"Standard merchant purchase (${ev['amount']})"
        else:
            ev["detail"] = "Routine billing receipt inquiry"
        events.append(ev)

    # 2. Plant 12 multi-stage Account Takeover (ATO) attack chains (5 steps each = 60 attack events)
    attacker_subnets = ["185.220.101.", "91.240.118.", "45.155.205.", "194.26.135."]
    planted_rings = []
    for r in range(12):
        ring_id = f"ATO-RING-{r+1:02d}"
        victim = f"usr_{1000 + (r * 13)}"
        att_ip = f"{attacker_subnets[r % len(attacker_subnets)]}{10 + r}"
        att_dev = f"dev_spoof_emu_{900 + r}"
        base_step = 120 + (r * 145)
        planted_rings.append({"ring_id": ring_id, "victim": victim, "attacker_ip": att_ip, "start_step": base_step})

        stages = [
            ("login", base_step, f"Burst of 14 failed credential-stuffing probes from TOR/VPS exit {att_ip} followed by valid login"),
            ("device", base_step + 4, f"New headless Chromium/Linux emulator fingerprint ({att_dev}) registered from {att_ip}"),
            ("support", base_step + 8, f"Chat support request asking to disable SMS 2FA due to 'lost phone' from {att_ip}"),
            ("transaction", base_step + 12, "Micro-authorization test charge ($1.00) to validate card token"),
            ("transaction", base_step + 16, "High-value wire/gift-card drain attempt ($4,850.00) — COMPLETE TAKEOVER")
        ]
        for s_idx, (ch, stp, desc) in enumerate(stages):
            events.append({
                "event_id": f"evt_ato_{r:02d}_{s_idx}",
                "step": stp,
                "channel": ch,
                "user_id": victim,
                "ip": att_ip,
                "device_id": att_dev,
                "geo": "RO-BUC" if r % 2 == 0 else "NL-AMS",
                "amount": 1.00 if s_idx == 3 else (4850.00 if s_idx == 4 else 0.0),
                "is_attack": True,
                "attack_ring": ring_id,
                "stage": s_idx + 1,
                "detail": desc
            })

    events.sort(key=lambda x: x["step"])
    out = {"total_events": len(events), "planted_rings": planted_rings, "events": events}
    out_p = Path(__file__).resolve().parent / "data/events_2000.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"GENERATED {len(events)} MULTI-CHANNEL EVENTS ({len(planted_rings)} PLANTED ATO RINGS) -> {out_p}")
    return out

if __name__ == "__main__":
    generate_dataset()
