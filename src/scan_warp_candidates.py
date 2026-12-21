#!/usr/bin/env python3
"""Conservative reachability checks for user-submitted WARP endpoint candidates.

This does not perform a WireGuard handshake or authenticate a MASQUE tunnel.
A TCP-open result is only a reachability hint and is never published as a
working subscription endpoint.
"""
from __future__ import annotations

import ipaddress
import json
import os
import socket
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "warp_manual_candidates.json"
REPORT = ROOT / "public" / "warp" / "candidate-scan.json"
ALLOWED_PORTS = {443, 500, 1701, 2408, 4500}
MAX_PER_RUN = 100
TIMEOUT = 2.5


def load_candidates():
    if not DATA.exists():
        return []
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    return raw if isinstance(raw, list) else []


def check(candidate):
    host = candidate["host"]
    port = int(candidate["port"])
    protocol = candidate.get("protocol", "unknown")
    result = {
        "host": host, "port": port, "protocol": protocol,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    # TCP can give a useful reachability signal for MASQUE's HTTPS transport.
    # It cannot establish that a MASQUE tunnel authenticates or that UDP/WG works.
    if protocol == "WireGuard":
        result.update(status="not_tested", detail="WireGuard requires a real UDP handshake and valid peer credentials.")
        return result
    started = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=TIMEOUT):
            result.update(status="tcp_open", tcp_ms=round((time.monotonic() - started) * 1000, 1),
                          detail="TCP port reachable only; MASQUE authentication/tunnel not verified.")
    except OSError as exc:
        result.update(status="unreachable", detail=str(exc)[:180])
    return result


def main():
    candidates = load_candidates()[:MAX_PER_RUN]
    results = [check(item) for item in candidates]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "notice": "TCP reachability is not proof of a working WARP/MASQUE or WireGuard tunnel. No candidate is auto-added to subscriptions.",
        "results": results,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Checked {len(results)} manual candidates; no endpoints were promoted to feeds.")


if __name__ == "__main__":
    main()
