#!/usr/bin/env python3
"""Rate-limited checks for manually submitted and current upstream MASQUE endpoints.

This is not a port-range scanner. It checks only exact endpoints present in
trusted upstream MASQUE feeds or submitted through the issue form. TCP-open
does not prove a working/authenticated MASQUE tunnel; WireGuard needs a real
UDP handshake and valid peer credentials.
"""
from __future__ import annotations

import ipaddress
import json
import socket
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "warp_manual_candidates.json"
REPORT = ROOT / "public" / "warp" / "candidate-scan.json"
UPSTREAM = "https://raw.githubusercontent.com/SeyedNG/proxy/refs/heads/main/"
AUTO_FEEDS = ("warp/xray-masque.txt", "warp/masque-mahsang.txt")
MAX_AUTO = 80
MAX_MANUAL = 100
MAX_TOTAL = 160
TIMEOUT = 2.5


def fetch_auto_candidates():
    found = []
    seen = set()
    for path in AUTO_FEEDS:
        try:
            request = urllib.request.Request(UPSTREAM + path, headers={"User-Agent": "Hamyar-WARP-Scanner/1.0"})
            with urllib.request.urlopen(request, timeout=12) as response:
                lines = response.read(2_000_000).decode("utf-8-sig", errors="replace").splitlines()
            for line in lines:
                line = line.strip()
                if not line.lower().startswith("masque://"):
                    continue
                parsed = urlsplit(line)
                host = parsed.hostname
                port = parsed.port or 443
                if not host or not (1 <= port <= 65535):
                    continue
                key = (host, port, "MASQUE")
                if key not in seen:
                    found.append({"host": host, "port": port, "protocol": "MASQUE", "source": path})
                    seen.add(key)
                if len(found) >= MAX_AUTO:
                    return found
        except Exception as exc:
            print(f"[warn] upstream feed unavailable {path}: {exc}")
    return found


def load_manual():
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
        "source": candidate.get("source", "manual submission"),
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    if protocol == "WireGuard":
        result.update(status="not_tested", detail="WireGuard requires a real UDP handshake and valid peer credentials.")
        return result
    started = time.monotonic()
    try:
        # Exact upstream/manual host only; no CIDR or neighboring address scan.
        with socket.create_connection((host, port), timeout=TIMEOUT):
            result.update(status="tcp_open", tcp_ms=round((time.monotonic() - started) * 1000, 1),
                          detail="TCP port reachable only; MASQUE authentication and tunnel not verified.")
    except OSError as exc:
        result.update(status="unreachable", detail=str(exc)[:180])
    return result


def main():
    automatic = fetch_auto_candidates()
    manual = load_manual()[:MAX_MANUAL]
    candidates = []
    seen = set()
    for item in automatic + manual:
        key = (item.get("host"), int(item.get("port", 443)), item.get("protocol", "unknown"))
        if key not in seen:
            candidates.append(item)
            seen.add(key)
        if len(candidates) >= MAX_TOTAL:
            break
    results = [check(item) for item in candidates]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "automatic_candidates": len(automatic),
        "manual_candidates": len(manual),
        "notice": "Automatic mode checks exact MASQUE endpoints found in the configured upstream feeds; it does not discover new IP ranges. TCP reachability is not proof of a working MASQUE tunnel. WireGuard requires a real handshake. No candidate is auto-added to subscriptions.",
        "results": results,
    }, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Checked {len(results)} exact endpoints ({len(automatic)} automatic, {len(manual)} manual); no endpoints promoted to feeds.")


if __name__ == "__main__":
    main()
