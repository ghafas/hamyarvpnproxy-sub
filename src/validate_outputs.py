#!/usr/bin/env python3
"""Fail the build if canonical subscriptions or generated client profiles are inconsistent."""
from __future__ import annotations

import base64
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import yaml
from build_subscriptions import parse_ss, protocol_of, remove_unsupported_finalmask

PUBLIC = Path("public")
PROTOCOLS = ("vless", "vmess", "trojan", "ss", "ssr", "hysteria", "hysteria2", "tuic", "wireguard", "socks")


def read_plain(path: Path) -> list[str]:
    if not path.exists():
        raise SystemExit(f"Missing required output: {path}")
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def read_b64(path: Path) -> list[str]:
    if not path.exists():
        raise SystemExit(f"Missing required output: {path}")
    raw = path.read_text(encoding="ascii").strip()
    if not raw:
        return []
    try:
        decoded = base64.b64decode(raw + "=" * (-len(raw) % 4), validate=True).decode("utf-8")
    except (ValueError, UnicodeError) as exc:
        raise SystemExit(f"Invalid Base64 subscription {path}: {exc}")
    return [line.strip() for line in decoded.splitlines() if line.strip()]


def contains_merge_finalmask(uri: str) -> bool:
    """Return whether a share link still carries an Xray merge mask."""
    for value in parse_qs(urlsplit(uri).query, keep_blank_values=True).get("fm", []):
        try:
            finalmask = json.loads(value)
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        if not isinstance(finalmask, dict):
            continue
        for transport in ("tcp", "udp"):
            masks = finalmask.get(transport, [])
            if isinstance(masks, list) and any(
                isinstance(mask, dict)
                and str(mask.get("type", "")).strip().lower() == "merge"
                for mask in masks
            ):
                return True
    return False


def main() -> None:
    health_path = PUBLIC / "health.json"
    if not health_path.exists():
        raise SystemExit("Missing public/health.json")
    health = json.loads(health_path.read_text(encoding="utf-8"))
    counts = health.get("protocol_counts", {})
    canonical = []

    for protocol in PROTOCOLS:
        plain = read_plain(PUBLIC / f"{protocol}-plain.txt")
        encoded = read_b64(PUBLIC / f"{protocol}.txt")
        if plain != encoded:
            raise SystemExit(f"{protocol}: Base64 and plain-text feeds differ")
        if len(plain) != len(set(plain)):
            raise SystemExit(f"{protocol}: duplicate URI found")
        if len(plain) != int(counts.get(protocol, -1)):
            raise SystemExit(f"{protocol}: health.json count does not match the actual feed")
        canonical.extend(plain)

    if len(canonical) != len(set(canonical)):
        raise SystemExit("Duplicate URI found across protocol feeds")

    all_plain = read_plain(PUBLIC / "all-plain.txt")
    all_encoded = read_b64(PUBLIC / "all.txt")
    if all_plain != all_encoded:
        raise SystemExit("all.txt and all-plain.txt differ")
    # The combined feed intentionally normalizes optional Xray finalmask
    # extensions for broad client compatibility. Compare against the same
    # normalized form of canonical protocol URIs, not the untouched originals.
    normalized_canonical = set()
    unsupported_xray_ss_ciphers = {"aes-128-cfb", "aes-192-cfb", "aes-256-cfb"}
    for original_uri in canonical:
        normalized_uri, _ = remove_unsupported_finalmask(original_uri)
        if protocol_of(normalized_uri) == "ss":
            ss_node = parse_ss(normalized_uri)
            if ss_node is None or ss_node.get("cipher") in unsupported_xray_ss_ciphers:
                continue
        normalized_canonical.add(normalized_uri)
    if any(uri not in normalized_canonical for uri in all_plain):
        raise SystemExit("Combined feed contains a URI absent from normalized protocol feeds")
    if any(contains_merge_finalmask(uri) for uri in all_plain):
        raise SystemExit("Combined feed still contains an unsupported merge finalmask")

    xray_plain = read_plain(PUBLIC / "xray-plain.txt")
    xray_encoded = read_b64(PUBLIC / "xray.txt")
    if xray_plain != xray_encoded:
        raise SystemExit("xray.txt and xray-plain.txt differ")
    if any(protocol_of(uri) not in {"vless", "vmess", "trojan", "ss"} for uri in xray_plain):
        raise SystemExit("Xray feed contains a protocol not supported by Xray-core")
    if any(uri not in set(all_plain) for uri in xray_plain):
        raise SystemExit("Xray feed contains a URI absent from the normalized combined feed")

    clash = yaml.safe_load((PUBLIC / "clash.yaml").read_text(encoding="utf-8"))
    names = [item.get("name") for item in clash.get("proxies", [])]
    if len(names) != len(set(names)):
        raise SystemExit("Duplicate proxy names in clash.yaml")
    for proxy in clash.get("proxies", []):
        if proxy.get("type") == "hysteria":
            auth = str(proxy.get("auth", ""))
            try:
                decoded_auth = base64.b64decode(auth, validate=True)
            except (ValueError, base64.binascii.Error) as exc:
                raise SystemExit(f"Invalid Base64 Hysteria auth in Clash proxy {proxy.get('name')}: {exc}")
            if not auth or base64.b64encode(decoded_auth).decode("ascii") != auth:
                raise SystemExit(f"Non-canonical Base64 Hysteria auth in Clash proxy {proxy.get('name')}")

    surfboard_text = (PUBLIC / "surfboard.conf").read_text(encoding="utf-8")
    if not surfboard_text.startswith("#!MANAGED-CONFIG https://ghafas.github.io/hamyarvpnproxy-sub/surfboard.conf"):
        raise SystemExit("Surfboard profile is missing its managed-config update header")
    if "[Proxy]" not in surfboard_text or "[Proxy Group]" not in surfboard_text or "[Rule]" not in surfboard_text:
        raise SystemExit("Surfboard profile is missing a required Surge section")
    proxy_section = surfboard_text.split("[Proxy]", 1)[1].split("[Proxy Group]", 1)[0]
    surfboard_proxy_lines = [line.strip() for line in proxy_section.splitlines() if line.strip() and not line.lstrip().startswith("#")]
    surfboard_names = [line.split(" = ", 1)[0].strip('"') for line in surfboard_proxy_lines]
    if len(surfboard_names) != len(set(surfboard_names)):
        raise SystemExit("Duplicate proxy names in Surfboard profile")
    surfboard_protocols = {"ss", "vmess", "vless", "trojan", "hysteria2", "tuic-v5", "socks5"}
    for line in surfboard_proxy_lines:
        if " = " not in line or len(line.split(" = ", 1)[1].split(",")) < 3:
            raise SystemExit(f"Malformed Surfboard proxy line: {line[:100]}")
        protocol = line.split(" = ", 1)[1].split(",", 1)[0].strip()
        if protocol not in surfboard_protocols:
            raise SystemExit(f"Unsupported protocol in Surfboard profile: {protocol}")

    singbox = json.loads((PUBLIC / "singbox.json").read_text(encoding="utf-8"))
    outbounds = singbox.get("outbounds", [])
    tags = [item.get("tag") for item in outbounds]
    if len(tags) != len(set(tags)):
        raise SystemExit("Duplicate outbound tags in singbox.json")

    print(
        "Output validation passed: "
        f"{len(canonical)} protocol entries, {len(all_plain)} Xray-safe combined entries."
    )


if __name__ == "__main__":
    main()
