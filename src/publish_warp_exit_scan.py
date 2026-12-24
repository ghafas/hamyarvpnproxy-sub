#!/usr/bin/env python3
"""Publish only WARP endpoints whose real tunnel exit was measured outside Iran.

The scan report is produced by WARPSCOUT. No WARP private keys or account
credentials are written to the public Pages tree.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public" / "warp"
INPUT = ROOT / "warp-scan.json"
TOOL_VERSION = "v0.19.0"


def main() -> None:
    if not INPUT.is_file():
        raise SystemExit(f"Missing WARPSCOUT report: {INPUT}")

    try:
        scan = json.loads(INPUT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Invalid WARPSCOUT JSON: {exc}") from exc

    if scan.get("version") != 1 or scan.get("proto") != "wg":
        raise SystemExit("Unexpected WARPSCOUT schema or protocol; refusing to publish")

    picks = scan.get("picks")
    if not isinstance(picks, list):
        raise SystemExit("WARPSCOUT report has no picks array")

    accepted: list[dict] = []
    seen: set[str] = set()
    for item in picks:
        if not isinstance(item, dict):
            continue
        endpoint = str(item.get("endpoint") or "").strip()
        country = str(item.get("seen_as") or "").strip().upper()
        loss = item.get("loss_pct")
        speed = item.get("speed_mbps")
        if not endpoint or not country or country == "IR":
            continue
        # Only publish endpoints with an actual tunnel measurement, no loss,
        # and a successful in-tunnel download sample.
        if item.get("torn") or not item.get("measured"):
            continue
        if not isinstance(loss, (int, float)) or loss > 0:
            continue
        if not isinstance(speed, (int, float)) or speed <= 0:
            continue
        if endpoint in seen:
            continue
        seen.add(endpoint)
        accepted.append({
            "endpoint": endpoint,
            "exit_country": country,
            "edge_node": item.get("node"),
            "edge_country": item.get("node_country"),
            "edge_city": item.get("node_city"),
            "endpoint_ping_ms": item.get("ping_ms"),
            "tunnel_ping_ms": item.get("tun_ping_ms"),
            "packet_loss_pct": loss,
            "download_mbps": speed,
        })

    if not accepted:
        raise SystemExit(
            "No endpoint met the non-Iran + durable tunnel + zero-loss + speed-test rules. "
            "Existing published files are intentionally left untouched."
        )

    accepted.sort(key=lambda row: (-row["download_mbps"], row["tunnel_ping_ms"] or 10**9))
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    report = {
        "project": "HamyarVpnProxy",
        "generated_at": now,
        "scanner": "WARPSCOUT " + TOOL_VERSION,
        "protocol": "WireGuard (WARP)",
        "tested_from": "GitHub-hosted Ubuntu runner",
        "country_field": "seen_as: actual exit country observed through each established WARP tunnel",
        "qualification": [
            "exit_country is known and is not IR",
            "tunnel survived the in-tunnel durability check",
            "measured packet loss is exactly 0%",
            "an in-tunnel download-speed sample succeeded",
        ],
        "important_limit": (
            "The country is measured from the GitHub-hosted runner. WARP exit region can depend "
            "on the source network/account; a client connecting from another ISP or country may "
            "see a different exit country. Re-test the imported endpoint on the target network."
        ),
        "scanned_total": scan.get("total", 0),
        "working_total": scan.get("working_count", 0),
        "published_total": len(accepted),
        "results": accepted,
    }

    PUBLIC.mkdir(parents=True, exist_ok=True)
    (PUBLIC / "non-iran-endpoints.txt").write_text(
        "".join(row["endpoint"] + "\n" for row in accepted), encoding="utf-8"
    )
    (PUBLIC / "non-iran-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Published {len(accepted)} measured non-Iran WARP endpoints "
        f"from {report['working_total']} working endpoints."
    )


if __name__ == "__main__":
    main()
