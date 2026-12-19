#!/usr/bin/env python3
"""Measure real download throughput through each candidate's own Sing-box tunnel."""
from __future__ import annotations

import base64
import json
import hashlib
import os
import shutil
import socket
import statistics
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

from build_subscriptions import SCHEMES, connection_fingerprint, decode_b64, protocol_of, uri_to_singbox

PUBLIC = Path("public")
SING_BOX = os.environ.get("SING_BOX_BIN", "sing-box")
PER_PROTOCOL = max(1, int(os.environ.get("SPEED_PER_PROTOCOL", "10")))
SAMPLES = max(1, int(os.environ.get("SPEED_SAMPLES", "3")))
TARGET_BYTES = max(262144, int(os.environ.get("SPEED_TEST_BYTES", "1500000")))
MIN_BYTES = max(262144, int(os.environ.get("SPEED_MIN_BYTES", str(int(TARGET_BYTES * 0.8)))))
DOWNLOAD_URL = os.environ.get("SPEED_TEST_URL", "https://speed.cloudflare.com/__down")
CONNECT_TIMEOUT = 12


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def read_candidates(protocol: str) -> list[str]:
    path = PUBLIC / f"tested-{protocol}.txt"
    if not path.exists():
        return []
    raw = path.read_text(encoding="ascii").strip()
    if not raw:
        return []
    try:
        decoded = decode_b64(raw)
    except (ValueError, UnicodeError):
        return []
    return list(dict.fromkeys(line.strip() for line in decoded.splitlines() if line.strip()))


def spread(items: list[str], limit: int) -> list[str]:
    items = list(dict.fromkeys(items))
    if len(items) <= limit:
        return items
    if limit == 1:
        return [items[0]]
    indexes = [round(i * (len(items) - 1) / (limit - 1)) for i in range(limit)]
    return [items[i] for i in dict.fromkeys(indexes)]


def download_sample(port: int) -> dict | None:
    started = time.monotonic()
    received = 0
    proxies = {
        "http": f"http://127.0.0.1:{port}",
        "https": f"http://127.0.0.1:{port}",
    }
    try:
        response = requests.get(
            DOWNLOAD_URL,
            params={"bytes": TARGET_BYTES, "cacheBust": time.time_ns()},
            proxies=proxies,
            stream=True,
            timeout=(8, 25),
            headers={
                "Cache-Control": "no-cache, no-store",
                "Pragma": "no-cache",
                "User-Agent": "HamyarVPNProxy-real-speed-test/1.0",
            },
        )
        try:
            if response.status_code != 200:
                return None
            for chunk in response.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                received += len(chunk)
                if received >= TARGET_BYTES:
                    break
        finally:
            response.close()
    except requests.RequestException:
        return None
    elapsed = time.monotonic() - started
    if received < MIN_BYTES or elapsed <= 0:
        return None
    return {
        "bytes": received,
        "duration_seconds": round(elapsed, 3),
        "mbps": round(received * 8 / elapsed / 1_000_000, 3),
    }


def test_candidate(uri: str) -> dict | None:
    try:
        outbound = uri_to_singbox(uri)
    except Exception as exc:
        print(f"conversion failed: {type(exc).__name__}", flush=True)
        return None
    if not isinstance(outbound, dict):
        return None

    outbound["tag"] = "candidate"
    port = free_port()
    config = {
        "log": {"level": "error"},
        "inbounds": [{
            "type": "mixed", "tag": "speed-in", "listen": "127.0.0.1",
            "listen_port": port,
        }],
        "outbounds": [outbound, {"type": "direct", "tag": "direct"}],
        "route": {"final": "candidate", "auto_detect_interface": True},
    }

    with tempfile.TemporaryDirectory(prefix="hamyar-speed-") as temp:
        config_path = Path(temp) / "config.json"
        config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        try:
            check = subprocess.run(
                [SING_BOX, "check", "-c", str(config_path)],
                capture_output=True, text=True, timeout=15,
            )
            if check.returncode:
                return None
            proc = subprocess.Popen(
                [SING_BOX, "run", "-c", str(config_path)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None

        try:
            deadline = time.monotonic() + 10
            ready = False
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    return None
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                        ready = True
                        break
                except OSError:
                    time.sleep(0.15)
            if not ready:
                return None

            samples = []
            for _ in range(SAMPLES):
                sample = download_sample(port)
                if sample is None:
                    return None
                samples.append(sample)
            speeds = [item["mbps"] for item in samples]
            median = statistics.median(speeds)
            stability = min(speeds) / median if median else 0
            score = median * (0.85 + 0.15 * stability)
            return {
                "uri": uri,
                "protocol": protocol_of(uri),
                "samples": samples,
                "sample_count": len(samples),
                "median_mbps": round(median, 3),
                "min_mbps": round(min(speeds), 3),
                "max_mbps": round(max(speeds), 3),
                "stability_ratio": round(stability, 4),
                "score": round(score, 3),
                "tested_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=4)


def write_feed(name: str, items: list[str]) -> None:
    raw = ("\n".join(items) + ("\n" if items else "")).encode("utf-8")
    (PUBLIC / f"{name}.txt").write_text(base64.b64encode(raw).decode("ascii") + ("\n" if raw else ""), encoding="ascii")
    (PUBLIC / f"{name}-plain.txt").write_text(raw.decode("utf-8"), encoding="utf-8")


def load_previous_history() -> dict:
    """Load the last published history snapshot; tolerate first-run and transient failures."""
    url = "https://ghafas.github.io/hamyarvpnproxy-sub/speed-history.json"
    try:
        response = requests.get(url, timeout=(5, 12), headers={"Cache-Control": "no-cache"})
        if response.ok:
            value = response.json()
            if isinstance(value, dict) and isinstance(value.get("snapshots"), list):
                return value
    except (requests.RequestException, ValueError):
        pass
    local = PUBLIC / "speed-history.json"
    if local.exists():
        try:
            value = json.loads(local.read_text(encoding="utf-8"))
            if isinstance(value, dict) and isinstance(value.get("snapshots"), list):
                return value
        except (OSError, ValueError):
            pass
    return {"snapshots": []}


def write_speed_ranked_profile(results: list[dict]) -> int:
    """Shortlist by measured download score; Sing-box urltest still chooses by latency."""
    source = PUBLIC / "singbox.json"
    if not source.exists() or not results:
        return 0
    try:
        config = json.loads(source.read_text(encoding="utf-8"))
        outbound_by_fingerprint = {}
        for outbound in config.get("outbounds", []):
            if outbound.get("type") in {"direct", "urltest", "selector"}:
                continue
            node = dict(outbound)
            tag = node.pop("tag", None)
            if tag:
                fingerprint = json.dumps(node, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                outbound_by_fingerprint[fingerprint] = tag
        tags = []
        for result in results:
            tag = outbound_by_fingerprint.get(connection_fingerprint(result["uri"]))
            if tag and tag not in tags:
                tags.append(tag)
            if len(tags) >= 10:
                break
        auto = next((item for item in config.get("outbounds", []) if item.get("tag") == "auto" and item.get("type") == "urltest"), None)
        if not tags or auto is None:
            return 0
        auto["outbounds"] = tags
        (PUBLIC / "singbox-speed-ranked.json").write_text(
            json.dumps(config, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8"
        )
        return len(tags)
    except (OSError, ValueError, TypeError, KeyError):
        return 0


def main() -> None:
    if not shutil.which(SING_BOX):
        raise SystemExit(f"sing-box binary not found: {SING_BOX}")
    results = []
    protocol_results = {}
    tested_count = 0

    for protocol in SCHEMES:
        candidates = spread(read_candidates(protocol), PER_PROTOCOL)
        passed = []
        for uri in candidates:
            tested_count += 1
            result = test_candidate(uri)
            if result:
                results.append(result)
                passed.append(result)
            print(
                f"speed-tested={tested_count} passed={len(results)} "
                f"protocol={protocol}",
                flush=True,
            )
        passed.sort(key=lambda item: item["score"], reverse=True)
        protocol_results[protocol] = passed
        write_feed(f"speedtest-{protocol}", [item["uri"] for item in passed])
        write_feed(f"top-{protocol}", [item["uri"] for item in passed[:10]])

    results.sort(key=lambda item: item["score"], reverse=True)
    write_feed("speedtest", [item["uri"] for item in results])
    write_feed("top10", [item["uri"] for item in results[:10]])
    write_feed("top25", [item["uri"] for item in results[:25]])
    fast = [item for item in results if item["median_mbps"] >= 5]
    write_feed("fast", [item["uri"] for item in fast])

    report = {
        "tested_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "method": "Three bounded HTTPS downloads through each candidate's own Sing-box tunnel",
        "download_url": DOWNLOAD_URL,
        "target_bytes_per_sample": TARGET_BYTES,
        "minimum_accepted_bytes_per_sample": MIN_BYTES,
        "samples_per_candidate": SAMPLES,
        "sampled_per_protocol": PER_PROTOCOL,
        "tested_count": tested_count,
        "passed_count": len(results),
        "fast_count": len(fast),
        "ranking": "median Mbps × (0.85 + 0.15 × min/median stability ratio)",
        "runner_note": "Measurements reflect this GitHub-hosted runner and route, not a user's ISP or local network.",
        "protocol_counts": {p: len(items) for p, items in protocol_results.items()},
        "results": results,
    }
    (PUBLIC / "speedtest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    history = load_previous_history()
    snapshots = history.get("snapshots", [])
    current_snapshot = {
        "tested_at": report["tested_at"],
        "tested_count": tested_count,
        "passed_count": len(results),
        "top": [
            {
                "id": hashlib.sha256(item["uri"].encode("utf-8")).hexdigest()[:16],
                "protocol": item["protocol"],
                "median_mbps": item["median_mbps"],
                "stability_ratio": item["stability_ratio"],
                "score": item["score"],
            }
            for item in results[:100]
        ],
    }
    if not snapshots or snapshots[-1].get("tested_at") != current_snapshot["tested_at"]:
        snapshots.append(current_snapshot)
    history = {
        "generated_at": report["tested_at"],
        "retention": "latest 56 scheduled snapshots (approximately 7 days at a 3-hour interval)",
        "identity": "SHA-256 prefix of the exact public share URI; remarks or formatting changes may create a new history identity",
        "snapshots": snapshots[-56:],
    }
    (PUBLIC / "speed-history.json").write_text(
        json.dumps(history, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8"
    )

    ranked_nodes = write_speed_ranked_profile(results)
    report["speed_ranked_nodes"] = ranked_nodes
    report["speed_ranked_profile"] = (
        "singbox-speed-ranked.json: runtime urltest chooses by latency among up to 10 nodes shortlisted by measured download score"
        if ranked_nodes else None
    )
    report["history_snapshots"] = len(history["snapshots"])
    (PUBLIC / "speedtest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Finished real download tests: {len(results)}/{tested_count} passed.", flush=True)


if __name__ == "__main__":
    main()
