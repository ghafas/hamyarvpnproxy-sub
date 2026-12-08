#!/usr/bin/env python3
"""Download the last published protocol feeds so temporary source outages do not erase nodes."""
from __future__ import annotations

import os
from pathlib import Path

import requests

from build_subscriptions import SCHEMES, decode_b64, protocol_of, plausible_uri

BASE_URL = os.environ.get(
    "PREVIOUS_SUBSCRIPTION_BASE",
    "https://ghafas.github.io/hamyarvpnproxy-sub",
).rstrip("/")
CACHE = Path("data/previous")


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers["User-Agent"] = "HamyarVPNProxy-previous-feed-cache/1.0"
    total = 0
    for protocol in SCHEMES:
        target = CACHE / f"{protocol}.txt"
        try:
            response = session.get(f"{BASE_URL}/{protocol}.txt", timeout=(8, 20))
            response.raise_for_status()
            body = response.text.strip()
            decoded = decode_b64(body) if body else ""
            valid = [
                line.strip()
                for line in decoded.splitlines()
                if line.strip()
                and protocol_of(line.strip()) == protocol
                and plausible_uri(line.strip())
            ]
            if valid:
                import base64
                payload = ("\n".join(dict.fromkeys(valid)) + "\n").encode("utf-8")
                target.write_text(base64.b64encode(payload).decode("ascii") + "\n", encoding="ascii")
                total += len(valid)
                print(f"Restored previous {protocol}: {len(valid)} candidates")
            else:
                print(f"No usable previous {protocol} feed; starting without cache")
        except (requests.RequestException, ValueError, UnicodeError) as exc:
            print(f"Previous {protocol} feed unavailable; continuing without it: {type(exc).__name__}")
    print(f"Restored {total} previous candidates in total.")


if __name__ == "__main__":
    main()
