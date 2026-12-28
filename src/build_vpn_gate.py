#!/usr/bin/env python3
"""Fetch the public VPN Gate API and publish OpenVPN profiles for the dashboard."""
from __future__ import annotations

import base64
import csv
import io
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://www.vpngate.net/api/iphone/"
OUT = Path("public/vpn-gate/servers.json")


def main() -> None:
    request = urllib.request.Request(API, headers={"User-Agent": "HamyarVPNProxy/1.0"})
    with urllib.request.urlopen(request, timeout=45) as response:
        raw = response.read().decode("utf-8-sig", errors="replace")

    lines = [line for line in raw.splitlines() if line and not line.startswith("*")]
    if not lines:
        raise RuntimeError("VPN Gate API returned no data")
    rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
    servers = []
    seen = set()
    for row in rows:
        host = (row.get("IP") or "").strip()
        country = (row.get("CountryShort") or "").strip().upper()
        encoded = (row.get("OpenVPN_ConfigData_Base64") or "").strip()
        if not host or not encoded or host in seen:
            continue
        try:
            profile = base64.b64decode(encoded, validate=True).decode("utf-8", errors="replace")
        except (ValueError, UnicodeError):
            continue
        if "<client>" not in profile and "client" not in profile[:500].lower():
            continue
        seen.add(host)
        def number(key: str) -> float:
            try:
                return float(row.get(key) or 0)
            except (TypeError, ValueError):
                return 0.0
        speed_bps = number("Speed")
        servers.append({
            "ip": host,
            "host": (row.get("HostName") or host).strip(),
            "country": country,
            "country_name": (row.get("CountryLong") or country).strip(),
            "ping_ms": number("Ping"),
            "speed_mbps": round(speed_bps / 1_000_000, 2),
            "sessions": int(number("NumVpnSessions")),
            "uptime_ms": int(number("Uptime")),
            "profile": profile,
        })

    if not servers:
        raise RuntimeError("VPN Gate response contained no usable OpenVPN profiles")
    servers.sort(key=lambda item: (item["ping_ms"] if item["ping_ms"] > 0 else 10**9,
                                   -item["speed_mbps"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "source": API,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(servers),
        "servers": servers,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Published {len(servers)} VPN Gate OpenVPN profiles to {OUT}")


if __name__ == "__main__":
    main()
