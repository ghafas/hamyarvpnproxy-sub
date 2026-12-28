#!/usr/bin/env python3
"""Fetch the public VPN Gate API and publish OpenVPN profiles for the dashboard."""
from __future__ import annotations

import base64
import csv
import io
import json
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

API = "https://www.vpngate.net/api/iphone/"
OUT = Path("public/vpn-gate/servers.json")
ZIP_OUT = Path("public/vpn-gate-profiles.zip")
PROFILE_DIR = Path("public/vpn-gate/profiles")


def decode_profile(value: str) -> str:
    # VPN Gate payloads are Base64; tolerate omitted padding and URL-safe alphabet.
    value = value.strip().replace("-", "+").replace("_", "/")
    value += "=" * (-len(value) % 4)
    decoded = base64.b64decode(value)
    return decoded.decode("utf-8-sig", errors="replace").strip()


def main() -> None:
    request = urllib.request.Request(API, headers={"User-Agent": "HamyarVPNProxy/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        raw = response.read().decode("utf-8-sig", errors="replace")

    lines = [line for line in raw.splitlines() if line.strip() and not line.startswith("*")]
    if not lines:
        raise RuntimeError("VPN Gate API returned no data")
    rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
    servers = []
    seen = set()
    skipped_no_profile = 0
    skipped_decode = 0
    for row in rows:
        host = (row.get("IP") or "").strip()
        country = (row.get("CountryShort") or "").strip().upper()
        encoded = (row.get("OpenVPN_ConfigData_Base64") or "").strip()
        if not host or host in seen:
            continue
        if not encoded:
            skipped_no_profile += 1
            continue
        try:
            profile = decode_profile(encoded)
        except (ValueError, UnicodeError):
            skipped_decode += 1
            continue
        # Do not require a literal "client" directive: valid exported profiles
        # can use different option layouts. A remote endpoint is the key check.
        if not profile or "remote " not in profile.lower():
            skipped_decode += 1
            continue

        def number(key: str) -> float:
            try:
                return float(row.get(key) or 0)
            except (TypeError, ValueError):
                return 0.0

        speed_bps = number("Speed")
        seen.add(host)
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
        raise RuntimeError(
            "VPN Gate API returned no usable OpenVPN profiles "
            f"(rows={len(rows)}, missing_profile={skipped_no_profile}, "
            f"invalid_profile={skipped_decode}, columns={list(rows[0].keys()) if rows else []})"
        )
    servers.sort(key=lambda item: (
        item["ping_ms"] if item["ping_ms"] > 0 else 10**9,
        -item["speed_mbps"],
    ))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "source": API,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(servers),
        "servers": servers,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # OpenVPN profiles are complete, independent configurations. Do not concatenate
    # them into one .ovpn file: certificates and options can differ per server.
    # Publish a ZIP subscription containing one importable .ovpn file per server.
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    for old_profile in PROFILE_DIR.glob("*.ovpn"):
        old_profile.unlink()
    with zipfile.ZipFile(ZIP_OUT, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for index, server in enumerate(servers, start=1):
            country = "".join(ch for ch in server["country"] if ch.isalnum()) or "XX"
            ip = server["ip"].replace(".", "-")
            filename = f"{index:04d}-{country}-{ip}.ovpn"
            profile_text = server["profile"].rstrip() + "\n"
            archive.writestr(filename, profile_text)
            (PROFILE_DIR / filename).write_text(profile_text, encoding="utf-8")

    print(
        f"Published {len(servers)} VPN Gate OpenVPN profiles to {OUT} "
        f"and {ZIP_OUT}; skipped missing={skipped_no_profile}, invalid={skipped_decode}"
    )


if __name__ == "__main__":
    main()
