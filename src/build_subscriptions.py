#!/usr/bin/env python3
"""Build protocol-separated Base64 subscriptions and a Mihomo/Clash YAML config."""
from __future__ import annotations

import base64
import json
import re
import socket
import time
import unicodedata
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, quote, unquote, urlencode, urlsplit, urlunsplit

import requests
import yaml
from bs4 import BeautifulSoup

CHANNELS = ("SOSkeyNET", "meliproxyy", "persianvpnhub", "oneclickvpnkeys", "VPNBaz", "surfboardv2ray")
OUTPUT_DIR = Path("public")
MAX_PAGES = 200
MAX_PER_PROTOCOL = 300
TIMEOUT = 25
SCHEMES = (
    "vless", "vmess", "trojan", "ss", "ssr",
    "hysteria", "hysteria2", "tuic", "wireguard", "socks",
)
CLASH_SCHEMES = {"vless", "vmess", "trojan", "ss", "hysteria", "hysteria2", "tuic", "socks"}
# Mihomo-supported Shadowsocks methods; never silently rename a cipher.
SUPPORTED_SS_CIPHERS = set("""aes-128-ctr aes-192-ctr aes-256-ctr aes-128-cfb aes-192-cfb aes-256-cfb aes-128-gcm aes-192-gcm aes-256-gcm aes-128-ccm aes-192-ccm aes-256-ccm aes-128-gcm-siv aes-256-gcm-siv chacha20-ietf chacha20 xchacha20 chacha20-ietf-poly1305 xchacha20-ietf-poly1305 chacha8-ietf-poly1305 xchacha8-ietf-poly1305 2022-blake3-aes-128-gcm 2022-blake3-aes-256-gcm 2022-blake3-chacha20-poly1305 lea-128-gcm lea-192-gcm lea-256-gcm rabbit128-poly1305 aegis-128l aegis-256 aez-384 deoxys-ii-256-128 rc4-md5 none""".split())
URI_RE = re.compile(r"(?i)(?:" + "|".join(map(re.escape, SCHEMES)) + r")://(?:(?!(?:" + "|".join(map(re.escape, SCHEMES)) + r")://)\S)+")
TRAILING = ".,;!)]}،؛" + chr(34) + chr(39)


def sanitize_control_chars(value):
    """Remove non-printable control characters from parsed remote proxy metadata."""
    if isinstance(value, str):
        return "".join(
            ch for ch in value
            if not unicodedata.category(ch).startswith("C")
        )
    if isinstance(value, list):
        return [sanitize_control_chars(item) for item in value]
    if isinstance(value, dict):
        return {
            sanitize_control_chars(key): sanitize_control_chars(item)
            for key, item in value.items()
        }
    return value


CONFIG_REMARK = "@HamyarVpnProxy"
COUNTRY_FLAGS: dict[str, str] = {}


def server_host(uri: str) -> str | None:
    """Extract the actual proxy endpoint host from a supported share URI."""
    scheme = protocol_of(uri)
    try:
        if scheme == "vmess":
            payload = uri.split("://", 1)[1].split("#", 1)[0]
            data = json.loads(decode_b64(payload))
            return str(data.get("add") or "").strip() or None
        if scheme == "ss":
            node = parse_ss(uri)
            return str(node.get("server") or "") if node else None
        if scheme == "ssr":
            decoded = decode_b64(uri.split("://", 1)[1].split("#", 1)[0])
            return decoded.split("/?", 1)[0].split(":")[0] or None
        return urlsplit(uri).hostname
    except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError):
        return None


def resolve_public_ip(host: str) -> str | None:
    """Resolve a hostname and ignore private, loopback and reserved addresses."""
    import ipaddress
    try:
        for item in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM):
            address = item[4][0].split("%", 1)[0]
            ip = ipaddress.ip_address(address)
            if ip.is_global:
                return str(ip)
    except (OSError, ValueError):
        pass
    return None


def lookup_country_flags(uris: list[str]) -> dict[str, str]:
    """Batch geolocate endpoint IPs; fall back to HTTPS lookups if batch API fails."""
    from concurrent.futures import ThreadPoolExecutor
    hosts = {host for uri in uris if (host := server_host(uri))}
    ip_to_hosts: dict[str, set[str]] = defaultdict(set)
    for host in hosts:
        ip = resolve_public_ip(host)
        if ip:
            ip_to_hosts[ip].add(host)
    ips = list(ip_to_hosts)
    result: dict[str, str] = {}

    for offset in range(0, len(ips), 100):
        batch = ips[offset:offset + 100]
        try:
            response = requests.post(
                "http://ip-api.com/batch?fields=status,query,countryCode",
                json=[{"query": ip} for ip in batch], timeout=20,
            )
            response.raise_for_status()
            rows = response.json()
            for row in rows if isinstance(rows, list) else []:
                if row.get("status") != "success":
                    continue
                code = str(row.get("countryCode") or "").upper()
                if len(code) != 2 or not code.isalpha():
                    continue
                flag = "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in code)
                for host in ip_to_hosts.get(str(row.get("query")), ()):
                    result[host] = flag
        except (requests.RequestException, ValueError, TypeError) as exc:
            print(f"Country batch lookup failed: {type(exc).__name__}")

    mapped_ips = {ip for ip, mapped_hosts in ip_to_hosts.items() if any(host in result for host in mapped_hosts)}
    missing = [ip for ip in ips if ip not in mapped_ips]
    if missing:
        def lookup_one(ip: str) -> tuple[str, str | None]:
            try:
                response = requests.get(
                    f"https://ipwho.is/{ip}",
                    params={"fields": "success,country_code"},
                    timeout=12,
                )
                response.raise_for_status()
                payload = response.json()
                code = str(payload.get("country_code") or "").upper()
                if payload.get("success") and len(code) == 2 and code.isalpha():
                    return ip, code
            except (requests.RequestException, ValueError, TypeError):
                pass
            return ip, None

        with ThreadPoolExecutor(max_workers=12) as pool:
            for ip, code in pool.map(lookup_one, missing):
                if not code:
                    continue
                flag = "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in code)
                for host in ip_to_hosts.get(ip, ()):
                    result[host] = flag
    print(f"Country lookup: {len(result)} of {len(hosts)} hosts mapped.")
    return result

def clean_uri(value: str) -> str:
    return value.rstrip(TRAILING)


def rename_uri(uri: str) -> str:
    """Replace source remarks with country flag + project channel without changing connection settings."""
    scheme = protocol_of(uri)
    host = server_host(uri)
    remark = f"{COUNTRY_FLAGS[host]} {CONFIG_REMARK}" if host in COUNTRY_FLAGS else CONFIG_REMARK
    if scheme == "vmess":
        try:
            prefix, payload = uri.split("://", 1)
            encoded, _, _old_fragment = payload.partition("#")
            data = json.loads(decode_b64(encoded))
            if isinstance(data, dict):
                data["ps"] = remark
                encoded = base64.b64encode(
                    json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                ).decode("ascii").rstrip("=")
                uri = f"{prefix}://{encoded}"
        except (ValueError, TypeError, UnicodeError, json.JSONDecodeError):
            pass
    elif scheme == "ssr":
        try:
            prefix, payload = uri.split("://", 1)
            encoded, separator, fragment = payload.partition("#")
            decoded = decode_b64(encoded)
            core, query_separator, query = decoded.partition("/?")
            if query_separator:
                params = parse_qsl(query, keep_blank_values=True)
                params = [(key, value) for key, value in params if key != "remarks"]
                params.append(("remarks", base64.urlsafe_b64encode(remark.encode()).decode().rstrip("=")))
                decoded = core + "/?" + urlencode(params)
            encoded = base64.urlsafe_b64encode(decoded.encode()).decode().rstrip("=")
            uri = f"{prefix}://{encoded}"
        except (ValueError, TypeError, UnicodeError):
            pass
    # Do not parse the whole URI here: malformed upstream IPv4 brackets can make
    # urllib.parse.urlsplit raise ValueError even though the share URI can be
    # retained safely. Only replace the display-name fragment.
    base_uri = uri.split("#", 1)[0]
    return f"{base_uri}#{quote(remark, safe='@')}"


def protocol_of(uri: str) -> str | None:
    scheme = uri.split("://", 1)[0].lower()
    return scheme if scheme in SCHEMES else None


def plausible_uri(uri: str) -> bool:
    """Strict syntax validation before publishing; never tests live reachability."""
    if not isinstance(uri, str) or len(uri) < 12 or any(ch.isspace() for ch in uri):
        return False
    scheme = protocol_of(uri)
    if not scheme:
        return False

    def valid_host_port(host: str | None, port: int | None) -> bool:
        return bool(host and host.strip("[]") and port is not None and 1 <= port <= 65535)

    def valid_uuid(value: str) -> bool:
        try:
            import uuid
            return str(uuid.UUID(value)) == value.lower()
        except (ValueError, AttributeError, TypeError):
            return False

    try:
        if scheme == "vmess":
            payload = uri.split("://", 1)[1].split("#", 1)[0]
            data = json.loads(decode_b64(payload))
            if not isinstance(data, dict):
                return False
            if not valid_host_port(str(data.get("add", "")).strip(), int(data.get("port", 0))):
                return False
            if not valid_uuid(str(data.get("id", ""))) or int(data.get("aid", 0)) < 0:
                return False
            if str(data.get("net", "tcp")).lower() not in {"tcp", "ws", "grpc", "http", "h2", "quic"}:
                return False
            return True

        if scheme == "ss":
            return parse_ss(uri) is not None

        if scheme == "ssr":
            decoded = decode_b64(uri.split("://", 1)[1].split("#", 1)[0])
            core = decoded.split("/?", 1)[0]
            fields = core.split(":")
            if len(fields) < 6:
                return False
            host, port_text, protocol, method, obfs = fields[:5]
            return valid_host_port(host, int(port_text)) and bool(protocol and method and obfs)

        if scheme == "wireguard":
            parts = urlsplit(uri)
            return valid_host_port(parts.hostname, parts.port)

        parts = urlsplit(uri)
        host, port = parts.hostname, parts.port
        if not valid_host_port(host, port):
            return False
        user, password = unquote(parts.username or ""), unquote(parts.password or "")
        q = query_options(parts)

        if scheme == "vless":
            if not valid_uuid(user):
                return False
            if q.get("type", "tcp").lower() not in {"tcp", "ws", "grpc", "http", "h2", "quic"}:
                return False
            security = q.get("security", "none").lower()
            if security not in {"none", "tls", "reality"}:
                return False
            if security == "reality" and not q.get("pbk"):
                return False
            return True
        if scheme == "trojan":
            return bool(user)
        if scheme == "tuic":
            return valid_uuid(user) and bool(password)
        if scheme == "hysteria2":
            return bool(user or password)
        if scheme == "hysteria":
            return bool(q.get("auth") or user or password)
        if scheme == "socks":
            return True
    except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError):
        return False
    return False


def to_base64(items: list[str]) -> str:
    raw = ("\n".join(items) + ("\n" if items else "")).encode("utf-8")
    encoded = base64.b64encode(raw).decode("ascii")
    return encoded + ("\n" if encoded else "")


def decode_b64(value: str) -> str:
    value += "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value.encode("ascii")).decode("utf-8")


def node_name(uri: str, host: str) -> str:
    flag = COUNTRY_FLAGS.get(host)
    return f"{flag} {CONFIG_REMARK}" if flag else CONFIG_REMARK


def query_options(parts):
    return {k: v[-1] for k, v in parse_qs(parts.query, keep_blank_values=True).items()}


def remove_unsupported_finalmask(uri: str) -> tuple[str, int]:
    """Remove Xray TCP/UDP merge masks from share links for older client cores.

    Keep the canonical protocol feeds untouched; only the combined Xray-safe
    feeds use this compatibility-normalized URI.
    """
    parts = urlsplit(uri)
    query_items = parse_qsl(parts.query, keep_blank_values=True)
    safe_items = []
    removed = 0
    for key, value in query_items:
        if key != "fm":
            safe_items.append((key, value))
            continue
        try:
            finalmask = json.loads(value)
        except (TypeError, ValueError, json.JSONDecodeError):
            safe_items.append((key, value))
            continue
        if not isinstance(finalmask, dict):
            safe_items.append((key, value))
            continue
        removed_here = 0
        for transport in ("tcp", "udp"):
            masks = finalmask.get(transport)
            if not isinstance(masks, list):
                continue
            kept = [
                mask for mask in masks
                if not (
                    isinstance(mask, dict)
                    and str(mask.get("type", "")).strip().lower() == "merge"
                )
            ]
            removed_here += len(masks) - len(kept)
            if kept:
                finalmask[transport] = kept
            else:
                finalmask.pop(transport, None)
        removed += removed_here
        if removed_here:
            if finalmask:
                safe_items.append((key, json.dumps(finalmask, ensure_ascii=False, separators=(",", ":"))))
        else:
            safe_items.append((key, value))
    if not removed:
        return uri, 0
    return urlunsplit(parts._replace(query=urlencode(safe_items))), removed


def add_transport(node: dict, q: dict, default_network: str = "tcp") -> None:
    network = q.get("type", default_network).lower()
    if network in {"ws", "grpc", "http", "h2"}:
        node["network"] = network
    if network == "ws":
        opts = {"path": q.get("path", "/")}
        if q.get("host"):
            opts["headers"] = {"Host": q["host"]}
        node["ws-opts"] = opts
    elif network == "grpc":
        node["grpc-opts"] = {"grpc-service-name": q.get("serviceName", q.get("service-name", ""))}


def parse_ss(uri: str) -> dict | None:
    parts = urlsplit(uri)
    payload = parts.netloc
    if "@" not in payload:
        try:
            decoded = decode_b64(payload.split("#", 1)[0])
            if "@" not in decoded:
                return None
            payload = decoded
        except Exception:
            return None
    userinfo, server = payload.rsplit("@", 1)
    if ":" not in server:
        return None
    host, port_text = server.rsplit(":", 1)
    try:
        port = int(port_text)
    except ValueError:
        return None
    if ":" not in userinfo:
        try:
            userinfo = decode_b64(userinfo)
        except Exception:
            return None
    userinfo = unquote(userinfo)
    method, password = userinfo.split(":", 1)
    method = method.strip().lower()
    password = password.strip()
    # Never rename a cipher to a different algorithm. Unsupported methods are
    # excluded so one bad SS entry cannot invalidate the entire Clash profile.
    if method not in SUPPORTED_SS_CIPHERS or not password:
        return None
    # SIP002/SS2022 keys must be valid Base64. Some feeds use Base64URL
    # (- and _) instead of standard Base64 (+ and /); normalize that alphabet
    # and padding, then verify the exact key size required by the cipher.
    ss2022_key_sizes = {
        "2022-blake3-aes-128-gcm": 16,
        "2022-blake3-aes-256-gcm": 32,
        "2022-blake3-chacha20-poly1305": 32,
    }
    if method in ss2022_key_sizes:
        try:
            key_text = password.replace("-", "+").replace("_", "/")
            key_bytes = base64.b64decode(
                key_text + "=" * (-len(key_text) % 4), validate=True
            )
        except (ValueError, base64.binascii.Error):
            return None
        if len(key_bytes) != ss2022_key_sizes[method]:
            return None
        password = base64.b64encode(key_bytes).decode("ascii")
    if not host.strip("[]") or not (1 <= port <= 65535):
        return None
    q = query_options(parts)
    # Plugin URI syntaxes differ between clients. Skip plugin nodes until they
    # can be translated completely rather than emit a broken partial config.
    if q.get("plugin"):
        return None
    return {"name": node_name(uri, host), "type": "ss", "server": host.strip("[]"),
            "port": port, "cipher": method, "password": password, "udp": True}


def normalize_hysteria_auth(value: str) -> str:
    """Return Hysteria v1 auth in the Base64 form expected by Mihomo."""
    raw = str(value or "")
    if not raw:
        return ""
    # Preserve already-encoded credentials; encode plain-text source values.
    try:
        decoded = base64.b64decode(raw + "=" * (-len(raw) % 4), validate=True)
        if base64.b64encode(decoded).decode("ascii").rstrip("=") == raw.rstrip("="):
            return base64.b64encode(decoded).decode("ascii")
    except (ValueError, base64.binascii.Error):
        pass
    return base64.b64encode(raw.encode("utf-8")).decode("ascii")


def uri_to_clash(uri: str) -> dict | None:
    scheme = protocol_of(uri)
    if scheme not in CLASH_SCHEMES:
        return None
    if scheme == "vmess":
        try:
            data = json.loads(decode_b64(uri.split("://", 1)[1].split("#", 1)[0]))
            host, port = data.get("add"), int(data.get("port"))
            if not host:
                return None
            node = {"name": node_name(uri, host), "type": "vmess", "server": host,
                    "port": port, "uuid": data.get("id", ""), "alterId": int(data.get("aid", 0)),
                    "cipher": data.get("scy") or "auto", "tls": str(data.get("tls", "")).lower() in {"tls", "true"}}
            network = data.get("net", "tcp")
            add_transport(node, {"type": network, "path": data.get("path", ""),
                                 "host": data.get("host", ""), "serviceName": data.get("path", "")})
            if data.get("sni"):
                node["servername"] = data["sni"]
            if data.get("fp"):
                node["client-fingerprint"] = data["fp"]
            return node
        except (ValueError, TypeError, KeyError, UnicodeError):
            return None
    if scheme == "ss":
        return parse_ss(uri)

    parts = urlsplit(uri)
    host = parts.hostname
    try:
        port = parts.port
    except ValueError:
        return None
    if not host or not port:
        return None
    q = query_options(parts)
    user = unquote(parts.username or "")
    password = unquote(parts.password or "")
    name = node_name(uri, host)

    if scheme == "socks":
        node = {"name": name, "type": "socks5", "server": host, "port": port}
        if user:
            node.update({"username": user, "password": password})
        return node
    if scheme == "vless":
        node = {"name": name, "type": "vless", "server": host, "port": port,
                "uuid": user, "network": q.get("type", "tcp"),
                "tls": q.get("security", "") in {"tls", "reality"}}
        add_transport(node, q)
        if q.get("sni"):
            node["servername"] = q["sni"]
        if q.get("alpn"):
            node["alpn"] = q["alpn"].split(",")
        if q.get("fp"):
            node["client-fingerprint"] = q["fp"]
        if q.get("security") == "reality":
            node["tls"] = True
            node["reality-opts"] = {"public-key": q.get("pbk", ""), "short-id": q.get("sid", "")}
        if q.get("flow"):
            node["flow"] = q["flow"]
        return node
    if scheme == "trojan":
        node = {"name": name, "type": "trojan", "server": host, "port": port, "password": user,
                "sni": q.get("sni", host), "udp": True}
        add_transport(node, q)
        if q.get("fp"):
            node["client-fingerprint"] = q["fp"]
        return node
    if scheme in {"hysteria", "hysteria2"}:
        node = {"name": name, "type": scheme, "server": host, "port": port}
        if scheme == "hysteria2":
            node["password"] = user or password
        else:
            node["auth"] = normalize_hysteria_auth(q.get("auth", user or password))
            if q.get("obfs"):
                node["obfs"] = q["obfs"]
            if q.get("obfsParam"):
                node["obfs-password"] = q["obfsParam"]
        if q.get("sni"):
            node["sni"] = q["sni"]
        if q.get("insecure") == "1":
            node["skip-cert-verify"] = True
        if q.get("obfs"):
            node["obfs"] = q["obfs"]
        if q.get("obfs-password"):
            node["obfs-password"] = q["obfs-password"]
        if q.get("upmbps"):
            node["up"] = int(q["upmbps"])
        if q.get("downmbps"):
            node["down"] = int(q["downmbps"])
        return node
    if scheme == "tuic":
        node = {"name": name, "type": "tuic", "server": host, "port": port,
                "uuid": user, "password": password, "udp": True,
                "congestion-controller": q.get("congestion_control", "bbr"),
                "sni": q.get("sni", host), "skip-cert-verify": q.get("allowInsecure") == "1"}
        if q.get("alpn"):
            node["alpn"] = q["alpn"].split(",")
        return node
    return None



SURFBOARD_SS_CIPHERS = {
    "aes-128-gcm", "aes-192-gcm", "aes-256-gcm",
    "chacha20-ietf-poly1305", "xchacha20-ietf-poly1305",
    "2022-blake3-aes-128-gcm", "2022-blake3-aes-256-gcm", "none",
}


def surfboard_value(value: object) -> str:
    """Quote Surge values when delimiters or whitespace require it."""
    text = str(value)
    if any(ch in text for ch in ',; ="') or "\\" in text:
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return text


def surfboard_line(name: str, protocol: str, host: str, port: int, *args: str) -> str:
    fields = [f"{surfboard_value(name)} = {protocol}", host, str(port), *args]
    return ", ".join(fields)


def uri_to_surfboard(uri: str) -> str | None:
    """Translate supported share links into Surfboard's Surge-style [Proxy] syntax."""
    scheme = protocol_of(uri)
    parts = urlsplit(uri)
    q = query_options(parts)
    name = node_name(uri, parts.hostname or "proxy")
    host = parts.hostname
    try:
        port = parts.port
    except ValueError:
        return None
    if scheme == "vmess":
        try:
            data = json.loads(decode_b64(uri.split("://", 1)[1].split("#", 1)[0]))
            host, port = str(data["add"]), int(data["port"])
            network = str(data.get("net", "tcp")).lower()
            if network not in {"tcp", "ws"}:
                return None
            args = [f"username={surfboard_value(data['id'])}"]
            if network == "ws":
                args.append("ws=true")
                args.append(f"ws-path={surfboard_value(data.get('path') or '/')}")
                ws_host = data.get("host")
                if ws_host:
                    args.append(f"ws-headers={surfboard_value('Host:' + str(ws_host))}")
            if str(data.get("tls", "")).lower() in {"tls", "true"}:
                args.append("tls=true")
                sni = data.get("sni") or data.get("host")
                if sni:
                    args.append(f"sni={surfboard_value(sni)}")
            return surfboard_line(name, "vmess", host, port, *args)
        except (ValueError, TypeError, KeyError, UnicodeError):
            return None
    if not host or not port:
        return None
    user = unquote(parts.username or "")
    password = unquote(parts.password or "")
    args: list[str] = []
    if scheme == "ss":
        node = parse_ss(uri)
        if not node or node["cipher"] not in SURFBOARD_SS_CIPHERS:
            return None
        args = [f"encrypt-method={node['cipher']}", f"password={surfboard_value(node['password'])}", "udp-relay=true"]
        return surfboard_line(name, "ss", node["server"], node["port"], *args)
    if scheme == "socks":
        if user:
            args.extend([surfboard_value(user), surfboard_value(password)])
        args.append("udp-relay=true")
        return surfboard_line(name, "socks5", host, port, *args)
    if scheme == "vless":
        if not user:
            return None
        args.append(f"username={surfboard_value(user)}")
        security = q.get("security", "none").lower()
        transport = q.get("type", "tcp").lower()
        if security == "tls":
            args.append("tls=true")
        elif security == "reality":
            if not q.get("pbk"):
                return None
            args.extend([
                f"reality-public-key={surfboard_value(q['pbk'])}",
                f"reality-short-id={surfboard_value(q.get('sid', ''))}",
            ])
        elif security != "none":
            return None
        sni = q.get("sni")
        if sni:
            args.append(f"sni={surfboard_value(sni)}")
        if q.get("alpn"):
            args.append(f"alpn={surfboard_value(q['alpn'])}")
        if q.get("flow"):
            args.append(f"flow={surfboard_value(q['flow'])}")
        if q.get("encryption"):
            args.append(f"encryption={surfboard_value(q['encryption'])}")
        # Surfboard supports plain VLESS transports too. Encryption is only
        # required for Vision over WS/HTTPUpgrade/XHTTP, not for every node.
        if q.get("flow", "").startswith("xtls-rprx-vision") and transport in {"ws", "httpupgrade", "xhttp", "splithttp", "grpc"} and not q.get("encryption"):
            return None
        if transport == "ws":
            args.extend(["ws=true", f"ws-path={surfboard_value(q.get('path') or '/')}"])
            if q.get("host"):
                args.append(f"ws-headers={surfboard_value('Host:' + q['host'])}")
        elif transport == "grpc":
            if security not in {"tls", "reality"}:
                return None
            args.extend(["grpc=true", f"grpc-service-name={surfboard_value(q.get('serviceName', q.get('service-name', '')))}"])
            if q.get("authority"):
                args.append(f"grpc-authority={surfboard_value(q['authority'])}")
        elif transport in {"xhttp", "splithttp"}:
            args.extend(["xhttp=true", f"xhttp-path={surfboard_value(q.get('path') or '/')}"])
            if q.get("host"):
                args.append(f"xhttp-host={surfboard_value(q['host'])}")
            if q.get("mode"):
                args.append(f"xhttp-mode={surfboard_value(q['mode'])}")
        elif transport not in {"tcp", "raw", "httpupgrade"}:
            return None
        elif transport == "httpupgrade":
            args.extend(["ws=true", "ws-http-upgrade=true", f"ws-path={surfboard_value(q.get('path') or '/')}"])
            if q.get("host"):
                args.append(f"ws-headers={surfboard_value('Host:' + q['host'])}")
        return surfboard_line(name, "vless", host, port, *args)
    if scheme == "trojan":
        if not user:
            return None
        args.extend([f"password={surfboard_value(user)}", f"sni={surfboard_value(q.get('sni', host))}"])
        if q.get("type") == "ws":
            args.extend(["ws=true", f"ws-path={surfboard_value(q.get('path') or '/')}"])
            if q.get("host"):
                args.append(f"ws-headers={surfboard_value('Host:' + q['host'])}")
        return surfboard_line(name, "trojan", host, port, *args)
    if scheme == "hysteria2":
        credential = user or password
        if not credential:
            return None
        args.append(f"password={surfboard_value(credential)}")
        if q.get("sni"):
            args.append(f"sni={surfboard_value(q['sni'])}")
        if q.get("insecure") == "1":
            args.append("skip-cert-verify=true")
        if q.get("obfs") == "salamander":
            obfs_password = q.get("obfs-password") or q.get("obfsParam")
            if not obfs_password:
                return None
            args.append(f"salamander-password={surfboard_value(obfs_password)}")
        elif q.get("obfs"):
            return None
        if q.get("pinSHA256"):
            args.append(f"server-cert-fingerprint-sha256={surfboard_value(q['pinSHA256'])}")
        return surfboard_line(name, "hysteria2", host, port, *args)
    if scheme == "tuic":
        if not user or not password:
            return None
        args.extend([f"uuid={surfboard_value(user)}", f"password={surfboard_value(password)}"])
        if q.get("alpn"):
            args.append(f"alpn={surfboard_value(q['alpn'])}")
        if q.get("sni"):
            args.append(f"sni={surfboard_value(q['sni'])}")
        if q.get("insecure") == "1" or q.get("allowInsecure") == "1":
            args.append("skip-cert-verify=true")
        return surfboard_line(name, "tuic-v5", host, port, *args)
    return None


def normalize_utls_fingerprint(value: object) -> str:
    """Return a fingerprint accepted by sing-box uTLS."""
    fingerprint = str(value or "").strip().lower()
    allowed = {"chrome", "firefox", "safari", "ios", "android", "edge", "360", "qq"}
    return fingerprint if fingerprint in allowed else "chrome"


def uri_to_singbox(uri: str) -> dict | None:
    """Translate a structurally valid share URI to a Sing-box outbound."""
    scheme = protocol_of(uri)
    if scheme not in {"vless", "vmess", "trojan", "ss", "hysteria", "hysteria2", "tuic", "socks"}:
        return None
    if scheme == "ss":
        parsed = parse_ss(uri)
        if not parsed:
            return None
        return {
            "type": "shadowsocks", "tag": node_name(uri, parsed["server"]),
            "server": parsed["server"], "server_port": parsed["port"],
            "method": parsed["cipher"], "password": parsed["password"],
        }

    if scheme == "vmess":
        try:
            data = json.loads(decode_b64(uri.split("://", 1)[1].split("#", 1)[0]))
            host = str(data["add"])
            port = int(data["port"])
            node = {
                "type": "vmess", "tag": node_name(uri, host),
                "server": host, "server_port": port, "uuid": str(data["id"]),
                "security": str(data.get("scy") or "auto"),
                "alter_id": int(data.get("aid", 0)),
            }
            network = str(data.get("net", "tcp")).lower()
            if network in {"ws", "grpc", "http"}:
                transport = {"type": network}
                if network == "ws":
                    transport["path"] = data.get("path") or "/"
                    if data.get("host"):
                        transport["headers"] = {"Host": data["host"]}
                elif network == "grpc":
                    transport["service_name"] = data.get("path", "")
                node["transport"] = transport
            if str(data.get("tls", "")).lower() in {"tls", "true"}:
                tls = {"enabled": True}
                server_name = data.get("sni") or data.get("host")
                if server_name:
                    tls["server_name"] = server_name
                if data.get("fp"):
                    tls["utls"] = {"enabled": True, "fingerprint": normalize_utls_fingerprint(data["fp"])}
                node["tls"] = tls
            return node
        except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError):
            return None

    parts = urlsplit(uri)
    host = parts.hostname
    try:
        port = parts.port
    except ValueError:
        return None
    if not host or not port:
        return None
    q = query_options(parts)
    user = unquote(parts.username or "")
    password = unquote(parts.password or "")
    node = {
        "tag": node_name(uri, host), "server": host, "server_port": port,
    }

    if scheme == "vless":
        node.update({"type": "vless", "uuid": user})
        flow = q.get("flow", "").strip().lower()
        # Official sing-box supports the standard Vision flow, but not Xray-fork
        # extensions such as xtls-rprx-vision-udp443. Skip incompatible nodes
        # in Sing-box exports rather than publish a profile that fails to import.
        if flow and flow != "xtls-rprx-vision":
            return None
        if flow:
            node["flow"] = flow
    elif scheme == "trojan":
        node.update({"type": "trojan", "password": user})
    elif scheme == "tuic":
        node.update({
            "type": "tuic", "uuid": user, "password": password,
            "congestion_control": q.get("congestion_control", "bbr"),
            "udp_relay_mode": q.get("udp_relay_mode", "native"),
        })
    elif scheme == "hysteria2":
        node.update({"type": "hysteria2", "password": user or password})
        if q.get("obfs"):
            node["obfs"] = {"type": q["obfs"], "password": q.get("obfs-password", q.get("obfsParam", ""))}
    elif scheme == "hysteria":
        node.update({"type": "hysteria", "auth_str": q.get("auth", user or password)})
        if q.get("obfs"):
            node["obfs"] = {"type": q["obfs"], "password": q.get("obfs-password", q.get("obfsParam", ""))}
        if q.get("upmbps"):
            node["up_mbps"] = int(q["upmbps"])
        if q.get("downmbps"):
            node["down_mbps"] = int(q["downmbps"])
    elif scheme == "socks":
        node["type"] = "socks"
        if user:
            node["username"] = user
            node["password"] = password

    security = q.get("security", "").lower()
    if scheme in {"vless", "trojan", "tuic", "hysteria", "hysteria2"} and (
        security in {"tls", "reality"} or q.get("sni") or scheme in {"trojan", "tuic", "hysteria", "hysteria2"}
    ):
        tls = {"enabled": True}
        server_name = q.get("sni") or q.get("servername") or host
        if server_name:
            tls["server_name"] = server_name
        if q.get("alpn"):
            tls["alpn"] = q["alpn"].split(",")
        if q.get("fp"):
            tls["utls"] = {"enabled": True, "fingerprint": normalize_utls_fingerprint(q["fp"])}
        if security == "reality":
            # Sing-box requires uTLS when a REALITY client is initialized.
            # Some share links omit fp; default those nodes to Chrome rather
            # than emitting a REALITY outbound that fails at startup.
            tls["utls"] = {
                "enabled": True, "fingerprint": normalize_utls_fingerprint(q.get("fp")),
            }
            tls["reality"] = {
                "enabled": True, "public_key": q.get("pbk", ""),
                "short_id": q.get("sid", ""),
            }
        if q.get("insecure") == "1" or q.get("allowInsecure") == "1":
            tls["insecure"] = True
        node["tls"] = tls

    network = q.get("type", "tcp").lower()
    if network in {"ws", "grpc", "http"}:
        transport = {"type": network}
        if network == "ws":
            transport["path"] = q.get("path", "/")
            if q.get("host"):
                transport["headers"] = {"Host": q["host"]}
        elif network == "grpc":
            transport["service_name"] = q.get("serviceName", q.get("service-name", ""))
        node["transport"] = transport
    return node


def unique_singbox_outbounds(items: list[str], label: str) -> tuple[list[dict], dict[str, int]]:
    """Translate share URIs to uniquely tagged Sing-box outbounds."""
    outbounds: list[dict] = []
    used_tags: set[str] = set()
    skipped: dict[str, int] = defaultdict(int)
    for uri in items:
        scheme = protocol_of(uri) or "unknown"
        try:
            node = uri_to_singbox(uri)
        except Exception as exc:
            print(f"Skipping malformed Sing-box {scheme} URI: {type(exc).__name__}")
            node = None
        if node is None:
            skipped[scheme] += 1
            continue
        base = node.get("tag") or node.get("server") or "proxy"
        tag, suffix = base, 2
        while tag in used_tags or tag in {"direct", "proxy", "auto"}:
            tag = f"{base}-{suffix}"
            suffix += 1
        node["tag"] = tag
        used_tags.add(tag)
        outbounds.append(node)
    return outbounds, dict(skipped)


def make_asteriskbox(items: list[str], label: str) -> tuple[str, int, dict[str, int]]:
    """Outbounds-only export; AsteriskBOX owns its Android VPN/TUN service."""
    outbounds, skipped = unique_singbox_outbounds(items, label)
    encoded = json.dumps({"outbounds": outbounds}, ensure_ascii=False, indent=2) + "\n"
    checked = json.loads(encoded)
    tags = [item["tag"] for item in checked["outbounds"]]
    if len(tags) != len(set(tags)):
        raise ValueError(f"Duplicate AsteriskBOX outbound tags in {label}")
    return encoded, len(outbounds), skipped


IR_CLASH_RULESET_URL = "https://raw.githubusercontent.com/farshidmousavii/iran-ip-ranges/main/dist/clash/iran.yaml"
IR_XRAY_RULES_URL = "https://raw.githubusercontent.com/farshidmousavii/iran-ip-ranges/main/dist/xray/iran.json"

def fetch_iran_rules(session: requests.Session) -> tuple[dict, dict, dict]:
    """Fetch optional Iran IP lists without making subscription generation depend on raw GitHub.

    The Android Sing-box profile intentionally uses only inline .ir domain routing,
    so it never downloads an iran-ip rule-set at startup.
    """
    sb = {"rules": []}  # Compatibility placeholder; make_singbox is self-contained.
    fallbacks = {
        "clash": {"payload": []},
        "xray": {"rules": []},
    }
    result = {}
    for key, url in (("clash", IR_CLASH_RULESET_URL), ("xray", IR_XRAY_RULES_URL)):
        try:
            response = session.get(url, timeout=TIMEOUT)
            response.raise_for_status()
            result[key] = yaml.safe_load(response.text) if key == "clash" else response.json()
        except (requests.RequestException, ValueError, yaml.YAMLError) as exc:
            print(f"Optional Iran {key} IP list unavailable; using .ir-domain-only fallback: {type(exc).__name__}")
            result[key] = fallbacks[key]
    clash, xray = result["clash"], result["xray"]
    if not isinstance(clash, dict) or not isinstance(clash.get("payload"), list):
        print("Invalid Iran Mihomo rules; using empty IP list.")
        clash = fallbacks["clash"]
    if not isinstance(xray, dict) or not isinstance(xray.get("rules"), list):
        print("Invalid Iran Xray rules; using .ir-domain-only fallback.")
        xray = fallbacks["xray"]
    for rule in xray["rules"]:
        if rule.get("type") == "field":
            rule["domain"] = list(dict.fromkeys(["domain:ir"] + rule.get("domain", [])))
            rule["outboundTag"] = "direct"
            break
    else:
        xray["rules"].insert(0, {"type": "field", "domain": ["domain:ir"], "outboundTag": "direct"})
    return sb, clash, xray

def make_singbox(items: list[str], label: str, iran_rules: dict) -> tuple[str, int, dict[str, int]]:
    """Standalone Android TUN config with automatic latency-based fallback.

    urltest measures reachability/latency only, not sustained download speed.
    """
    server_outbounds, skipped = unique_singbox_outbounds(items, label)
    server_tags = [item["tag"] for item in server_outbounds]
    outbounds = list(server_outbounds)
    if server_tags:
        outbounds.extend([
            {"type": "direct", "tag": "direct"},
            {"type": "urltest", "tag": "auto", "outbounds": server_tags,
             "url": "https://www.gstatic.com/generate_204", "interval": "1m",
             "tolerance": 0, "interrupt_exist_connections": False},
            {"type": "selector", "tag": "proxy",
             "outbounds": ["auto"] + server_tags + ["direct"],
             "default": "auto", "interrupt_exist_connections": True},
        ])
        final_tag = "proxy"
    else:
        outbounds.append({"type": "direct", "tag": "direct"})
        final_tag = "direct"
    config = {
        "log": {"level": "warn"},
        "dns": {
            "servers": [
                {"tag": "proxy-dns", "type": "https", "server": "1.1.1.1",
                 "detour": "proxy" if server_tags else "direct"},
                {"tag": "local-dns", "type": "local"},
            ],
            "rules": [
                {"domain_suffix": ["ir"], "server": "local-dns"},
                {"clash_mode": "Direct", "server": "local-dns"},
                {"clash_mode": "Global", "server": "proxy-dns"},
            ],
            "final": "proxy-dns" if server_tags else "local-dns",
            "strategy": "prefer_ipv4",
            "independent_cache": True,
        },
        "inbounds": [
            {"type": "tun", "tag": "tun-in", "interface_name": "tun0",
             "address": ["172.19.0.1/30", "fdfe:dcba:9876::1/126"],
             "mtu": 9000, "auto_route": True, "strict_route": True, "stack": "system",
             "platform": {"http_proxy": {"enabled": True, "server": "127.0.0.1",
                                         "server_port": 7990}}},
            {"type": "mixed", "tag": "mixed-in", "listen": "127.0.0.1",
             "listen_port": 7991},
        ],
        "outbounds": outbounds,
        "route": {
            # Avoid a startup-time dependency on raw.githubusercontent.com.
            # Iran domains still bypass the proxy; IP-range rules are omitted
            # from this self-contained mobile subscription.
            "auto_detect_interface": True,
            "default_domain_resolver": "local-dns",
            "final": final_tag,
            "rules": [
                {"domain_suffix": ["ir"], "outbound": "direct"},
                {"domain": ["raw.githubusercontent.com", "www.gstatic.com",
                            "security.cloudflare-dns.com"], "action": "resolve"},
                {"inbound": ["tun-in", "mixed-in"], "action": "sniff"},
                {"inbound": ["tun-in", "mixed-in"], "action": "resolve"},
                {"action": "hijack-dns", "protocol": "dns"},
                {"port": 53, "action": "hijack-dns"},
            ],
        },
    }
    encoded = json.dumps(config, ensure_ascii=False, indent=2) + "\n"
    checked = json.loads(encoded)
    checked_tags = [item["tag"] for item in checked["outbounds"]]
    if len(checked_tags) != len(set(checked_tags)):
        raise ValueError(f"Duplicate Sing-box outbound tags in {label}")
    selectors = [item for item in checked["outbounds"] if item.get("type") == "selector"]
    if selectors:
        missing = set(selectors[0].get("outbounds", [])) - set(checked_tags)
        if missing:
            raise ValueError(f"Sing-box selector in {label} references missing outbounds: {sorted(missing)}")
    if not checked["inbounds"] or checked["inbounds"][0]["type"] != "tun":
        raise ValueError(f"Missing Android TUN inbound in {label}")
    return encoded, len(server_tags), skipped

OPENPROXYLIST_URL = "https://raw.githubusercontent.com/roosterkid/openproxylist/main/V2RAY_RAW.txt"
SHADOWMERE_URL = "https://shadowmere.xyz/api/b64sub/"
PATTERNIHA_URL = "https://raw.githubusercontent.com/patterniha/Free-Configs/main/configs.txt"
KIZYAK_URL = "https://raw.githubusercontent.com/Maskkost93/kizyak-vpn-4.0/refs/heads/main/kizyakbeta8.txt"
XRAY_CONFIG_TOOLKIT_URL = "https://raw.githubusercontent.com/wuqb2i4f/xray-config-toolkit/main/output/base64/mix-uri"
NIREVIL_SSTIME_URL = "https://raw.githubusercontent.com/NiREvil/vless/main/sub/SSTime"
HAMEDP71_URL = "https://raw.githubusercontent.com/hamedp-71/Sub_Checker_Creator/refs/heads/main/final.txt"
SHADOWS_BACK_URL = "https://shadows-back.pages.dev/"
LANTERN_WORKER_URL = "https://lantern.darkpx.workers.dev/sub"

# Public GitHub feeds selected for recent updates, popularity and curated/verified output.
RADIKAL_VERIFIED_URL = "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main/verified/configs.txt"
RADIKAL_TOP100_URL = "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main/top100.txt"
MORPHEUS_LITE_URL = "https://raw.githubusercontent.com/morpheusadam/v2ray-config/main/subs/bundles/lite.txt"
MORPHEUS_BEST_URL = "https://raw.githubusercontent.com/morpheusadam/v2ray-config/main/subs/bundles/best.txt"
AU1RXX_V2RAY_URL = "https://raw.githubusercontent.com/Au1rxx/free-vpn-subscriptions/main/output/v2ray-base64.txt"
NEXUS_LIGHT_URL = "https://raw.githubusercontent.com/ninjastrikers/nexus-nodes/main/configs/light.txt"


def fetch_external_feed(session: requests.Session, url: str) -> list[str]:
    """Fetch a public raw share-link feed; tolerate plain text or Base64 lists."""
    response = session.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    body = response.text.strip()
    if not body:
        return []
    candidates = [body]
    try:
        decoded = decode_b64(body)
        if decoded and any(f"{scheme}://" in decoded.lower() for scheme in SCHEMES):
            candidates.insert(0, decoded)
    except (ValueError, UnicodeError):
        pass
    text = max(candidates, key=lambda value: sum(value.lower().count(f"{scheme}://") for scheme in SCHEMES))
    found, seen = [], set()
    for raw in URI_RE.findall(text):
        uri = rename_uri(clean_uri(raw))
        protocol = protocol_of(uri)
        if protocol and uri not in seen and plausible_uri(uri):
            seen.add(uri)
            found.append(uri)
    return found


def fetch_page(session: requests.Session, channel: str, before: int | None = None) -> tuple[str, list[int]]:
    params = {"before": before} if before else None
    response = session.get(f"https://t.me/s/{channel}", params=params, timeout=TIMEOUT)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    chunks: list[str] = []
    message_ids: list[int] = []
    for node in soup.select(".tgme_widget_message"):
        match = re.search(r"/(\d+)$", node.get("data-post", ""))
        if match:
            message_ids.append(int(match.group(1)))
        text_node = node.select_one(".tgme_widget_message_text")
        if text_node:
            # Telegram renders inline code as <code> and multiline code blocks
            # as <pre><code>. Include the regular message text plus explicit
            # code/pre extraction so proxy URIs inside formatted blocks are
            # never lost if Telegram changes surrounding markup.
            chunks.append(text_node.get_text(" ", strip=True))
        for code_node in node.select(".tgme_widget_message_text code, .tgme_widget_message_text pre"):
            code_text = code_node.get_text("\\n", strip=True)
            if code_text:
                chunks.append(code_text)
        for anchor in node.select("a[href]"):
            href = anchor.get("href", "")
            if re.match(r"(?i)^(?:" + "|".join(SCHEMES) + r")://", href):
                chunks.append(href)
    return "\n".join(chunks), message_ids


def clash_proxy(uri: str, index: int) -> dict | None:
    p = urlsplit(uri); q = parse_qs(p.query); scheme = p.scheme.lower()
    name = unquote(p.fragment) if p.fragment else f'{scheme}-{index}'
    host, port = p.hostname, p.port
    if not host or not port: return None
    def val(k, default=''): return unquote(q.get(k, [default])[0])
    sni = val('sni', val('servername', host)); network = val('type', 'tcp').lower()
    if scheme == 'vmess':
        try:
            raw = p.netloc + p.path; raw += '=' * (-len(raw) % 4)
            d = json.loads(base64.urlsafe_b64decode(raw).decode())
            n = {'name': name, 'type': 'vmess', 'server': d['add'], 'port': int(d['port']), 'uuid': d['id'], 'alterId': int(d.get('aid', 0)), 'cipher': d.get('scy', 'auto'), 'udp': True}
            net = d.get('net', 'tcp')
            if net != 'tcp': n['network'] = net
            if d.get('tls') == 'tls': n.update({'tls': True, 'servername': d.get('sni') or d.get('host') or d['add'], 'client-fingerprint': d.get('fp', 'chrome')})
            if net == 'ws':
                n['ws-opts'] = {'path': d.get('path') or '/'}
                if d.get('host'): n['ws-opts']['headers'] = {'Host': d['host']}
            if net == 'grpc': n['grpc-opts'] = {'grpc-service-name': d.get('path', '')}
            return n
        except (ValueError, KeyError, TypeError, UnicodeError): return None
    if scheme == 'vless':
        n = {'name': name, 'type': 'vless', 'server': host, 'port': port, 'uuid': unquote(p.username or ''), 'udp': True}
        security = val('security', val('tls'))
        if security in ('tls', 'reality'):
            n.update({'tls': True, 'servername': sni, 'client-fingerprint': val('fp', 'chrome')})
            if security == 'reality' or val('pbk'): n['reality-opts'] = {'public-key': val('pbk'), 'short-id': val('sid')}
        if val('flow'): n['flow'] = val('flow')
        if network == 'ws':
            n.update({'network': 'ws', 'ws-opts': {'path': val('path', '/')}})
            if val('host'): n['ws-opts']['headers'] = {'Host': val('host')}
        elif network == 'grpc': n.update({'network': 'grpc', 'grpc-opts': {'grpc-service-name': val('serviceName')}})
        return n
    if scheme == 'trojan':
        n = {'name': name, 'type': 'trojan', 'server': host, 'port': port, 'password': unquote(p.username or ''), 'sni': sni, 'udp': True}
        if val('allowInsecure') in ('1', 'true'): n['skip-cert-verify'] = True
        if network == 'ws':
            n.update({'network': 'ws', 'ws-opts': {'path': val('path', '/')}})
            if val('host'): n['ws-opts']['headers'] = {'Host': val('host')}
        return n
    if scheme == 'ss':
        try:
            user = unquote(p.username or '')
            if not user:
                raw = p.netloc.split('#')[0]; raw += '=' * (-len(raw) % 4)
                decoded = base64.urlsafe_b64decode(raw).decode(); auth, addr = decoded.rsplit('@', 1)
            else: auth, addr = user, f'{host}:{port}'
            if ':' not in auth: auth += ':' + base64.urlsafe_b64decode(auth + '=' * (-len(auth) % 4)).decode().split(':', 1)[1]
            method, password = auth.split(':', 1); sh, sp = addr.rsplit(':', 1)
            return {'name': name, 'type': 'ss', 'server': sh.strip('[]'), 'port': int(sp), 'cipher': method, 'password': password, 'udp': True}
        except (ValueError, UnicodeError, TypeError): return None
    if scheme == 'hysteria2':
        return {'name': name, 'type': 'hysteria2', 'server': host, 'port': port, 'password': unquote(p.username or ''), 'sni': sni, 'skip-cert-verify': val('insecure') == '1', 'udp': True}
    if scheme == 'hysteria':
        return {'name': name, 'type': 'hysteria', 'server': host, 'port': port, 'auth': unquote(p.username or ''), 'sni': sni, 'skip-cert-verify': val('insecure') == '1', 'udp': True}
    if scheme == 'tuic':
        return {'name': name, 'type': 'tuic', 'server': host, 'port': port, 'uuid': unquote(p.username or ''), 'password': unquote(p.password or ''), 'sni': sni, 'congestion-controller': val('congestion_control', 'bbr'), 'udp': True}
    if scheme == 'socks':
        n = {'name': name, 'type': 'socks5', 'server': host, 'port': port, 'udp': True}
        if p.username is not None: n['username'] = unquote(p.username)
        if p.password is not None: n['password'] = unquote(p.password)
        return n
    return None

def make_clash(items: list[str]) -> tuple[str, int]:
    nodes = []; used = set()
    for i, uri in enumerate(items, 1):
        node = clash_proxy(uri, i)
        if not node: continue
        base = node['name']; name = base; j = 2
        while name in used: name = f'{base}-{j}'; j += 1
        node['name'] = name; used.add(name); nodes.append(node)
    names = [n['name'] for n in nodes]
    cfg = {'mixed-port': 7890, 'allow-lan': False, 'mode': 'rule', 'log-level': 'info', 'proxies': nodes,
           'proxy-groups': [{'name': 'PROXY', 'type': 'select', 'proxies': ['AUTO', 'DIRECT']},
                            {'name': 'AUTO', 'type': 'url-test', 'proxies': names, 'url': 'https://www.gstatic.com/generate_204', 'interval': 300, 'tolerance': 100}],
           'rules': ['MATCH,PROXY']}
    return yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), len(nodes)

def connection_fingerprint(uri: str) -> str:
    """Identify the actual connection, ignoring source remarks and URI formatting.

    The normalized Sing-box outbound captures protocol, endpoint, credentials,
    TLS/Reality, transport and protocol-specific options. If parsing is not
    possible, fall back to the exact URI so distinct unknown forms are retained.
    """
    try:
        node = uri_to_singbox(uri)
        if node is not None:
            node.pop("tag", None)
            return json.dumps(node, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError):
        pass
    return "uri:" + uri


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0 (compatible; hamyarvpnproxy-sub/1.2; +https://github.com/ghafas/hamyarvpnproxy-sub)"})
    iran_singbox_rules, iran_clash_rules, iran_xray_rules = fetch_iran_rules(session)
    (OUTPUT_DIR / "xray-iran-routing.json").write_text(json.dumps(iran_xray_rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUTPUT_DIR / "clash-iran-rules.yaml").write_text(yaml.safe_dump(iran_clash_rules, allow_unicode=True, sort_keys=False), encoding="utf-8")
    # Collect each source independently. A busy first channel must not consume
    # the global protocol quota before the remaining channels are scanned.
    custom_cfg_path = Path("data/custom_sources.json")
    custom_cfg = {"channels": [], "feeds": []}
    if custom_cfg_path.exists():
        try:
            loaded_cfg = json.loads(custom_cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded_cfg, dict):
                custom_cfg.update(loaded_cfg)
        except (ValueError, OSError) as exc:
            print(f"Custom source config could not be read; using built-in sources only: {exc}")
    custom_channels = [str(x).strip() for x in custom_cfg.get("channels", []) if str(x).strip()]
    custom_feeds = [
        item for item in custom_cfg.get("feeds", [])
        if isinstance(item, dict) and item.get("name") and item.get("url")
    ]
    active_channels = tuple(dict.fromkeys((*CHANNELS, *custom_channels)))
    custom_feed_names = [str(item["name"]) for item in custom_feeds]

    per_channel: dict[str, dict[str, list[str]]] = {}
    pages = 0
    for channel in active_channels:
        channel_found: dict[str, list[str]] = defaultdict(list)
        channel_seen: dict[str, set[str]] = defaultdict(set)
        before = None
        channel_pages = 0
        for _ in range(MAX_PAGES):
            try:
                page_text, ids = fetch_page(session, channel, before)
            except requests.RequestException as exc:
                print(f"Fetch stopped for @{channel} after {channel_pages} pages: {exc}")
                break
            pages += 1
            channel_pages += 1
            for raw_uri in URI_RE.findall(page_text):
                uri = rename_uri(clean_uri(raw_uri))
                protocol = protocol_of(uri)
                if not protocol or uri in channel_seen[protocol] or not plausible_uri(uri):
                    continue
                if len(channel_found[protocol]) >= MAX_PER_PROTOCOL:
                    continue
                channel_seen[protocol].add(uri)
                channel_found[protocol].append(uri)
            if not ids:
                break
            oldest = min(ids)
            if before is not None and oldest >= before:
                break
            before = oldest
            time.sleep(0.35)
        per_channel[channel] = channel_found
        channel_counts = ", ".join(
            f"{p}={len(channel_found.get(p, []))}" for p in SCHEMES
            if channel_found.get(p)
        )
        print(f"Scanned @{channel}: {channel_pages} pages; {channel_counts or 'no valid configs found'}.")

    # Add public subscription feeds independently; one failed source must not
    # prevent the other feeds from being collected.
    for source_name, source_url in (
        ("OpenProxyList", OPENPROXYLIST_URL),
        ("Shadowmere", SHADOWMERE_URL),
        ("Patterniha", PATTERNIHA_URL),
        ("Kizyak", KIZYAK_URL),
        ("XrayConfigToolkit", XRAY_CONFIG_TOOLKIT_URL),
        ("NiREvilSSTime", NIREVIL_SSTIME_URL),
        ("SubCheckerCreator", HAMEDP71_URL),
        ("ShadowsBack", SHADOWS_BACK_URL),
        ("LanternWorker", LANTERN_WORKER_URL),
        ("GitHub-Radikal-Verified", RADIKAL_VERIFIED_URL),
        ("GitHub-Radikal-Top100", RADIKAL_TOP100_URL),
        ("GitHub-Morpheus-Lite", MORPHEUS_LITE_URL),
        ("GitHub-Morpheus-Best", MORPHEUS_BEST_URL),
        ("GitHub-Au1rxx", AU1RXX_V2RAY_URL),
        ("GitHub-Nexus-Light", NEXUS_LIGHT_URL),
        *((str(item["name"]), str(item["url"])) for item in custom_feeds),
    ):
        try:
            external_items = fetch_external_feed(session, source_url)
            external_found: dict[str, list[str]] = defaultdict(list)
            for uri in external_items:
                protocol = protocol_of(uri)
                if protocol and len(external_found[protocol]) < MAX_PER_PROTOCOL:
                    external_found[protocol].append(uri)
            per_channel[source_name] = external_found
            print(f"Fetched {source_name}: " + ", ".join(f"{p}={len(v)}" for p, v in external_found.items()))
        except requests.RequestException as exc:
            print(f"{source_name} fetch failed; continuing with other sources: {exc}")
            per_channel[source_name] = defaultdict(list)

        # Retain previously published candidates as a fallback source. This cache is
    # fetched before the build; temporary Telegram/raw-feed outages must not
    # silently erase configurations that were published in the previous cycle.
    previous_found: dict[str, list[str]] = defaultdict(list)
    previous_dir = Path("data/previous")
    for protocol in SCHEMES:
        cache_path = previous_dir / f"{protocol}.txt"
        if not cache_path.exists():
            continue
        try:
            cached_text = decode_b64(cache_path.read_text(encoding="ascii").strip())
        except (ValueError, UnicodeError):
            print(f"Previous {protocol} cache is invalid; ignoring it.")
            continue
        for line in cached_text.splitlines():
            uri = rename_uri(line.strip())
            if protocol_of(uri) == protocol and plausible_uri(uri) and uri not in previous_found[protocol]:
                previous_found[protocol].append(uri)
    per_channel["PreviousPublished"] = previous_found

    # Merge sources fairly in round-robin order, deduplicating globally and
    # enforcing the final cap only after every channel has been collected.
    found: dict[str, list[str]] = defaultdict(list)
    seen: dict[str, set[str]] = defaultdict(set)
    duplicates_removed: dict[str, int] = defaultdict(int)
    source_order = (*active_channels, "GitHub-Radikal-Top100", "GitHub-Radikal-Verified",
                    "GitHub-Morpheus-Lite", "GitHub-Morpheus-Best", "GitHub-Au1rxx",
                    "GitHub-Nexus-Light", "OpenProxyList",
                    "Shadowmere", "Patterniha", "Kizyak", "XrayConfigToolkit",
                    "NiREvilSSTime", "SubCheckerCreator", "ShadowsBack",
                    "LanternWorker", *custom_feed_names, "PreviousPublished")
    for protocol in SCHEMES:
        source_lists = [per_channel[channel].get(protocol, []) for channel in source_order]
        max_source_count = max((len(items) for items in source_lists), default=0)
        for index in range(max_source_count):
            for items in source_lists:
                if index >= len(items):
                    continue
                uri = items[index]
                # URI-level comparison misses nodes whose only differences are
                # remarks, query ordering, percent-encoding or equivalent syntax.
                fingerprint = connection_fingerprint(uri)
                if fingerprint in seen[protocol]:
                    duplicates_removed[protocol] += 1
                    continue
                seen[protocol].add(fingerprint)
                found[protocol].append(uri)
                if len(found[protocol]) >= MAX_PER_PROTOCOL:
                    break
            if len(found[protocol]) >= MAX_PER_PROTOCOL:
                break

    # Determine each proxy endpoint's country once, then apply the flag to all exported formats.
    all_found_uris = [uri for protocol in SCHEMES for uri in found.get(protocol, [])]
    COUNTRY_FLAGS.update(lookup_country_flags(all_found_uris))
    for protocol in SCHEMES:
        found[protocol] = [rename_uri(uri) for uri in found.get(protocol, [])]

    for protocol in SCHEMES:
        protocol_items = found.get(protocol, [])
        (OUTPUT_DIR / f"{protocol}.txt").write_text(to_base64(protocol_items), encoding="ascii")
        (OUTPUT_DIR / f"{protocol}-plain.txt").write_text(
            "\n".join(protocol_items) + ("\n" if protocol_items else ""),
            encoding="utf-8",
        )
    # Xray-based clients reject some legacy Shadowsocks ciphers and older
    # client cores do not register the newer Xray TCP/UDP "merge" finalmask.
    # Keep canonical per-protocol feeds untouched, but normalize only the
    # combined Xray-safe feeds so one unsupported mask cannot stop the profile.
    combined = [uri for protocol in SCHEMES for uri in found.get(protocol, [])]
    XRAY_UNSUPPORTED_SS_CIPHERS = {"aes-128-cfb", "aes-192-cfb", "aes-256-cfb"}
    xray_safe_combined = []
    excluded_xray_ss = 0
    removed_merge_masks = 0
    for uri in (uri for protocol in SCHEMES for uri in found.get(protocol, [])):
        uri, removed = remove_unsupported_finalmask(uri)
        removed_merge_masks += removed
        if protocol_of(uri) == "ss":
            ss_node = parse_ss(uri)
            if ss_node is None or ss_node.get("cipher") in XRAY_UNSUPPORTED_SS_CIPHERS:
                excluded_xray_ss += 1
                continue
        xray_safe_combined.append(uri)
    (OUTPUT_DIR / "all.txt").write_text(to_base64(xray_safe_combined), encoding="ascii")
    # Generic plain-text feed for Xray clients: excludes legacy SS CFB methods
    # and removes unsupported "merge" finalmask entries while preserving the node.
    (OUTPUT_DIR / "all-plain.txt").write_text(
        "\n".join(xray_safe_combined) + ("\n" if xray_safe_combined else ""),
        encoding="utf-8",
    )

    country_index: dict[str, list[str]] = defaultdict(list)
    for uri in xray_safe_combined:
        host = server_host(uri)
        flag = COUNTRY_FLAGS.get(host or "")
        if not flag:
            continue
        code = "".join(chr(ord(ch) - 0x1F1E6 + ord("A")) for ch in flag)
        if len(code) == 2 and code.isalpha():
            country_index[code].append(uri)
    (OUTPUT_DIR / "country-configs.json").write_text(
        json.dumps({"countries": dict(country_index)}, ensure_ascii=False),
        encoding="utf-8",
    )
    # Separate combined feeds without the Shadowsocks (ss://) protocol.
    # All other discovered protocols, including SSR, remain available.
    no_ss_combined = [
        uri for uri in xray_safe_combined if protocol_of(uri) != "ss"
    ]
    (OUTPUT_DIR / "all-no-ss.txt").write_text(
        to_base64(no_ss_combined), encoding="ascii"
    )
    (OUTPUT_DIR / "all-no-ss-plain.txt").write_text(
        "\n".join(no_ss_combined) + ("\n" if no_ss_combined else ""),
        encoding="utf-8",
    )

    # A genuinely Xray-core-compatible combined feed. Keep the broad
    # multi-protocol feed above separate: Hysteria, TUIC, SSR and WireGuard
    # links must not be advertised as Xray share links.
    xray_protocols = {"vless", "vmess", "trojan", "ss"}
    xray_combined = [
        uri for uri in xray_safe_combined
        if protocol_of(uri) in xray_protocols
    ]
    (OUTPUT_DIR / "xray.txt").write_text(to_base64(xray_combined), encoding="ascii")
    (OUTPUT_DIR / "xray-plain.txt").write_text(
        "\n".join(xray_combined) + ("\n" if xray_combined else ""),
        encoding="utf-8",
    )
    (OUTPUT_DIR / "tested.txt").write_text("", encoding="ascii")

    # Surfboard requires Surge-style INI, not Clash YAML or raw share links.
    surfboard_nodes = []
    surfboard_names = set()
    surfboard_skipped = defaultdict(int)
    for protocol in SCHEMES:
        for uri in found.get(protocol, []):
            try:
                line = uri_to_surfboard(uri)
            except Exception as exc:
                print(f"Skipping malformed Surfboard {protocol} URI: {type(exc).__name__}")
                line = None
            if line is None:
                surfboard_skipped[protocol] += 1
                continue
            base_name = node_name(uri, urlsplit(uri).hostname or "proxy")
            unique_name = base_name
            suffix = 2
            while unique_name in surfboard_names:
                unique_name = f"{base_name}-{suffix}"
                suffix += 1
            if unique_name != base_name:
                line = f"{surfboard_value(unique_name)}" + line[line.index(" = "):]
            surfboard_names.add(unique_name)
            surfboard_nodes.append((unique_name, line))

    surfboard_lines = [
        "#!MANAGED-CONFIG https://ghafas.github.io/hamyarvpnproxy-sub/surfboard.conf interval=10800 strict=true",
        "[General]",
        "dns-server = system",
        "proxy-test-url = http://www.gstatic.com/generate_204",
        "internet-test-url = http://www.gstatic.cn/generate_204",
        "test-timeout = 5",
        "",
        "[Proxy]",
        *[line for _, line in surfboard_nodes],
        "",
        "[Proxy Group]",
    ]
    if surfboard_nodes:
        # Avoid a multi-megabyte single line: Surfboard supports include-all-proxies.
        surfboard_lines.extend([
            "Proxy = select, AUTO, include-all-proxies=true",
            "AUTO = url-test, include-all-proxies=true, url=http://www.gstatic.com/generate_204, interval=300",
        ])
    else:
        surfboard_lines.append("Proxy = select, DIRECT")
    surfboard_lines.extend(["", "[Rule]", "DOMAIN-SUFFIX,ir,DIRECT", "FINAL,Proxy", ""])
    (OUTPUT_DIR / "surfboard.conf").write_text("\n".join(surfboard_lines), encoding="utf-8")
    surfboard_skipped_summary = ", ".join(
        f"{protocol}={count}" for protocol, count in sorted(surfboard_skipped.items()) if count
    )
    print(f"Surfboard profile: {len(surfboard_nodes)} compatible nodes; skipped unsupported: {surfboard_skipped_summary or 'none'}.")

    clash_nodes = []
    clash_seen = set()
    clash_names = set()
    clash_skipped = defaultdict(int)
    for protocol in SCHEMES:
        for uri in found.get(protocol, []):
            try:
                node = uri_to_clash(uri)
            except Exception as exc:
                print(f"Skipping malformed {protocol} URI: {type(exc).__name__}")
                node = None
            if node is None:
                clash_skipped[protocol] += 1
                continue
            node = sanitize_control_chars(node)
            key = (node.get("type"), node.get("server"), node.get("port"), node.get("name"))
            if key in clash_seen:
                continue
            clash_seen.add(key)
            # Clash/Mihomo requires proxy names to be unique across the whole list.
            base_name = str(node.get("name") or node.get("server") or "proxy")
            unique_name = base_name
            suffix = 2
            while unique_name in clash_names:
                unique_name = f"{base_name}-{suffix}"
                suffix += 1
            node["name"] = unique_name
            clash_names.add(unique_name)
            clash_nodes.append(node)

    clash_config = {
        "mixed-port": 7890,
        "allow-lan": False,
        "mode": "rule",
        "log-level": "warning",
        "ipv6": True,
        "proxies": clash_nodes,
        "rule-providers": {"iran-ip": {"type": "http", "behavior": "ipcidr", "format": "yaml", "url": IR_CLASH_RULESET_URL, "interval": 43200, "path": "./rules/iran-ip.yaml"}},
        "proxy-groups": [
            {"name": "PROXY", "type": "select", "proxies": ["AUTO"] + [n["name"] for n in clash_nodes]},
            {"name": "AUTO", "type": "url-test", "url": "https://www.gstatic.com/generate_204",
             "interval": 300, "tolerance": 100, "proxies": [n["name"] for n in clash_nodes]},
        ] if clash_nodes else [],
        "rules": ["DOMAIN-SUFFIX,ir,DIRECT", "RULE-SET,iran-ip,DIRECT", "MATCH,PROXY"] if clash_nodes else ["DOMAIN-SUFFIX,ir,DIRECT", "RULE-SET,iran-ip,DIRECT"],
    }
    # Validate the final document before publishing. A malformed node or a
    # dangling group reference must never reach users as a broken subscription.
    clash_text = json.dumps(clash_config, ensure_ascii=False, indent=2) + "\n"
    validated = yaml.safe_load(clash_text)
    proxy_names = [item["name"] for item in validated.get("proxies", [])]
    if len(proxy_names) != len(set(proxy_names)):
        raise ValueError("Duplicate proxy names in generated Clash config")
    known_names = set(proxy_names) | {"DIRECT", "REJECT"}
    for group in validated.get("proxy-groups", []):
        missing = set(group.get("proxies", [])) - known_names - {g["name"] for g in validated.get("proxy-groups", [])}
        if missing:
            raise ValueError(f"Proxy group {group.get('name')} references missing nodes: {sorted(missing)}")
    for proxy in validated.get("proxies", []):
        if proxy.get("type") == "ss" and proxy.get("cipher") not in SUPPORTED_SS_CIPHERS:
            raise ValueError(f"Unsupported Shadowsocks cipher emitted: {proxy.get('cipher')}")

    (OUTPUT_DIR / "clash.yaml").write_text(clash_text, encoding="utf-8")

    # Separate Clash/Mihomo profiles for each supported protocol.
    clash_protocol_types = {
        "vless": {"vless"}, "vmess": {"vmess"}, "trojan": {"trojan"},
        "ss": {"ss"}, "hysteria": {"hysteria"}, "hysteria2": {"hysteria2"},
        "tuic": {"tuic"}, "socks": {"socks5"},
    }
    clash_protocol_counts = {}
    for protocol, node_types in clash_protocol_types.items():
        protocol_nodes = [node.copy() for node in clash_nodes if node.get("type") in node_types]
        protocol_names = [node["name"] for node in protocol_nodes]
        protocol_config = {
            "mixed-port": 7890, "allow-lan": False, "mode": "rule",
            "log-level": "warning", "ipv6": True, "proxies": protocol_nodes,
            "rule-providers": {"iran-ip": {"type": "http", "behavior": "ipcidr", "format": "yaml", "url": IR_CLASH_RULESET_URL, "interval": 43200, "path": f"./rules/iran-ip-{protocol}.yaml"}},
            "proxy-groups": [
                {"name": "PROXY", "type": "select", "proxies": ["AUTO"] + protocol_names},
                {"name": "AUTO", "type": "url-test", "url": "https://www.gstatic.com/generate_204",
                 "interval": 300, "tolerance": 100, "proxies": protocol_names},
            ] if protocol_nodes else [],
            "rules": ["DOMAIN-SUFFIX,ir,DIRECT", "RULE-SET,iran-ip,DIRECT", "MATCH,PROXY"] if protocol_nodes else ["DOMAIN-SUFFIX,ir,DIRECT", "RULE-SET,iran-ip,DIRECT"],
        }
        protocol_text = json.dumps(protocol_config, ensure_ascii=False, indent=2) + "\n"
        yaml.safe_load(protocol_text)
        (OUTPUT_DIR / f"clash-{protocol}.yaml").write_text(protocol_text, encoding="utf-8")
        clash_protocol_counts[protocol] = len(protocol_nodes)

    # Shared canonical list is created before either exporter.
    singbox_items = [uri for protocol in SCHEMES for uri in found.get(protocol, [])]

    # AsteriskBOX owns its VPN/TUN service and builds selectors in its importer.
    # Keep this feed outbounds-only for compatibility.
    asteriskbox_text, asteriskbox_count, asteriskbox_skipped = make_asteriskbox(singbox_items, "asteriskbox-all")
    (OUTPUT_DIR / "asteriskbox.json").write_text(asteriskbox_text, encoding="utf-8")
    asteriskbox_no_ss_items = [uri for uri in singbox_items if protocol_of(uri) != "ss"]
    asteriskbox_no_ss_text, asteriskbox_no_ss_count, _ = make_asteriskbox(asteriskbox_no_ss_items, "asteriskbox-no-ss")
    (OUTPUT_DIR / "asteriskbox-no-ss.json").write_text(asteriskbox_no_ss_text, encoding="utf-8")
    asteriskbox_protocol_counts = {}
    for protocol in SCHEMES:
        text_config, count, _ = make_asteriskbox(found.get(protocol, []), f"asteriskbox-{protocol}")
        (OUTPUT_DIR / f"asteriskbox-{protocol}.json").write_text(text_config, encoding="utf-8")
        asteriskbox_protocol_counts[protocol] = count

    # Structural collection health; live verification is reported separately.
    build_health = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sources": [*active_channels, "OpenProxyList", "Shadowmere", "Patterniha", "Kizyak", "XrayConfigToolkit", "NiREvilSSTime", "SubCheckerCreator", "ShadowsBack", "GitHub-Radikal-Verified", "GitHub-Radikal-Top100", "GitHub-Morpheus-Lite", "GitHub-Morpheus-Best", "GitHub-Au1rxx", "GitHub-Nexus-Light", *custom_feed_names, "PreviousPublished"],
        "protocol_counts": {p: len(found.get(p, [])) for p in SCHEMES},
        "total_unique_structurally_valid": sum(len(found.get(p, [])) for p in SCHEMES),
        "duplicates_removed": {p: duplicates_removed.get(p, 0) for p in SCHEMES},
        "max_per_protocol": MAX_PER_PROTOCOL,
        "live_verified": False,
    }
    (OUTPUT_DIR / "health.json").write_text(json.dumps(build_health, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Sing-box exports are generated from the same validated canonical URI set.
    singbox_text, singbox_count, singbox_skipped = make_singbox(singbox_items, "all", iran_singbox_rules)
    (OUTPUT_DIR / "singbox.json").write_text(singbox_text, encoding="utf-8")
    singbox_no_ss_items = [uri for uri in singbox_items if protocol_of(uri) != "ss"]
    singbox_no_ss_text, singbox_no_ss_count, singbox_no_ss_skipped = make_singbox(singbox_no_ss_items, "no-ss", iran_singbox_rules)
    (OUTPUT_DIR / "singbox-no-ss.json").write_text(singbox_no_ss_text, encoding="utf-8")
    singbox_protocol_counts = {}
    for protocol in SCHEMES:
        text_config, count, skipped = make_singbox(found.get(protocol, []), protocol, iran_singbox_rules)
        (OUTPUT_DIR / f"singbox-{protocol}.json").write_text(text_config, encoding="utf-8")
        singbox_protocol_counts[protocol] = count

    singbox_link_protocols = ("vless", "vmess", "trojan", "ss", "hysteria", "hysteria2", "tuic", "socks")
    singbox_links = "\n".join(
        f"<li><a href=\"singbox-{p}.json\">{p.upper()} ({singbox_protocol_counts[p]} compatible outbounds)</a></li>"
        for p in singbox_link_protocols
    )


    links = "\n".join(
        f'<li><a href="{p}.txt">{p.upper()} Base64 ({len(found.get(p, []))})</a> · '
        f'<a href="{p}-plain.txt">Plain text</a></li>' for p in SCHEMES
    )
    (OUTPUT_DIR / "index.html").write_text(
        f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>V2ray Subscription Links</title>
<style>body{{font:16px system-ui;max-width:680px;margin:3rem auto;padding:0 1rem;line-height:1.6}}a{{display:block;margin:.4rem 0}}</style>
<h1>V2ray Subscription Links</h1>
<p>Latest unique configurations, maximum {MAX_PER_PROTOCOL} per protocol.</p>
<a href="all.txt">ALL protocols Base64 ({len(xray_safe_combined)})</a>\n<a href="all-plain.txt">ALL protocols plain text ({len(xray_safe_combined)})</a>\n<a href="all-no-ss.txt">ALL except Shadowsocks Base64 ({len(no_ss_combined)})</a>\n<a href="all-no-ss-plain.txt">ALL except Shadowsocks plain text ({len(no_ss_combined)})</a>
<a href="clash.yaml">Clash / Mihomo YAML ({len(clash_nodes)} compatible nodes)</a>
<a href="clash-iran-rules.yaml">Iran IP rule-provider for Clash / Mihomo</a>
<a href="xray-iran-routing.json">Iran Direct routing rules for Xray / v2ray</a>
<h2>Clash / Mihomo by protocol</h2>
<ul>{"\n".join(f'<li><a href="clash-{p}.yaml">{p.upper()} ({clash_protocol_counts[p]} nodes)</a></li>' for p in clash_protocol_types)}</ul>
<a href="singbox.json">Universal Sing-box JSON for Sing-box-compatible apps ({singbox_count} compatible outbounds)</a>
<h2>Sing-box JSON subscriptions by protocol</h2>
<p>Direct JSON links for importing a single protocol into Sing-box-compatible clients:</p>
<ul>{singbox_links}</ul>
<a href="singbox-no-ss.json">Sing-box without Shadowsocks ({singbox_no_ss_count} compatible outbounds)</a>
<a href="tested.txt">Real-transfer-tested · Base64 (populated after speed-test job)</a>
<a href="tested-plain.txt">Real-transfer-tested · Plain text</a>
<ul>{links}</ul>
<p>Sources: <a href="https://t.me/SOSkeyNET">@SOSkeyNET</a> · <a href="https://t.me/meliproxyy">@meliproxyy</a> · <a href="https://t.me/persianvpnhub">@persianvpnhub</a> · <a href="https://t.me/oneclickvpnkeys">@oneclickvpnkeys</a> · <a href="https://t.me/VPNBaz">@VPNBaz</a> · <a href="https://t.me/surfboardv2ray">@surfboardv2ray</a> · <a href="https://raw.githubusercontent.com/patterniha/Free-Configs/main/configs.txt">Patterniha</a> · <a href="https://raw.githubusercontent.com/Maskkost93/kizyak-vpn-4.0/refs/heads/main/kizyakbeta8.txt">Kizyak</a> · <a href="https://raw.githubusercontent.com/wuqb2i4f/xray-config-toolkit/main/output/base64/mix-uri">Xray Config Toolkit</a> · <a href="https://raw.githubusercontent.com/NiREvil/vless/main/sub/SSTime">NiREvil SSTime</a> · <a href="https://raw.githubusercontent.com/hamedp-71/Sub_Checker_Creator/refs/heads/main/final.txt">Sub Checker Creator</a> · <a href="https://shadows-back.pages.dev/">Shadows Back</a> · <a href="https://raw.githubusercontent.com/morpheusadam/v2ray-config/main/subs/bundles/best.txt">Morpheus Best</a> · <a href="https://raw.githubusercontent.com/Au1rxx/free-vpn-subscriptions/main/output/v2ray-base64.txt">Au1rxx</a></p>
</html>""", encoding="utf-8")
    counts = ", ".join(f"{p}={len(found.get(p, []))}" for p in SCHEMES)
    skipped = ", ".join(f"{p}={n}" for p, n in sorted(clash_skipped.items()) if n)
    print(f"Scanned {pages} pages; kept {len(combined)} valid unique URIs (cap {MAX_PER_PROTOCOL}/protocol).")
    print(counts)
    print(f"Clash/Mihomo nodes: {len(clash_nodes)}; skipped unsupported/unparsed: {skipped or 'none'}.")
    print(f"Excluded {excluded_xray_ss} Shadowsocks nodes from Xray-safe combined feeds.")
    print(f"Removed {removed_merge_masks} unsupported Xray merge-mask entries from combined feeds.")
    print(f"Wrote no-SS combined feeds with {len(no_ss_combined)} configurations.")
    print(f"Sing-box outbounds: {singbox_count}; skipped: {singbox_skipped or 'none'}.")
    print(f"Sing-box no-SS outbounds: {singbox_no_ss_count}; skipped: {singbox_no_ss_skipped or 'none'}.")
    print("Wrote protocol feeds, combined feeds, Clash YAML, Sing-box JSON exports and empty tested.txt.")


if __name__ == "__main__":
    main()
