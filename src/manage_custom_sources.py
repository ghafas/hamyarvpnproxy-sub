#!/usr/bin/env python3
"""Apply a maintainer-submitted source-manager issue to the custom source registry."""
import json, os, re, sys
from pathlib import Path

event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
issue = event.get("issue", {})
body = issue.get("body") or ""
if not issue.get("title", "").startswith("[Hamyar Source Manager]"):
    raise SystemExit("Not a Hamyar source-manager request.")

def field(key):
    match = re.search(rf"(?im)^\\s*{re.escape(key)}\\s*:\\s*(.*?)\\s*$", body)
    return match.group(1).strip() if match else ""

action, kind, name, value = (field(k) for k in ("ACTION", "TYPE", "NAME", "VALUE"))
if action not in {"add", "remove"} or kind not in {"channel", "feed"}:
    raise SystemExit("Invalid action or source type.")
if not name or len(name) > 60 or not re.fullmatch(r"[A-Za-z0-9 _.-]+", name):
    raise SystemExit("Name must be 1-60 characters using English letters, digits, spaces, dot, underscore or dash.")

path = Path("data/custom_sources.json")
data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"channels": [], "feeds": []}
data.setdefault("channels", [])
data.setdefault("feeds", [])

if kind == "channel":
    channel = value.removeprefix("@").strip()
    if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", channel):
        raise SystemExit("Invalid Telegram channel username.")
    if action == "add":
        if channel not in data["channels"]:
            data["channels"].append(channel)
    else:
        data["channels"] = [x for x in data["channels"] if x.lower() != channel.lower()]
else:
    from urllib.parse import urlsplit
    url = value.strip()
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise SystemExit("Subscription feeds must use a public HTTPS URL without embedded credentials.")
    host = parsed.hostname.lower()
    if host in {"localhost"} or host.endswith((".localhost", ".local", ".internal")) or re.fullmatch(r"\\d{1,3}(?:\\.\\d{1,3}){3}", host):
        raise SystemExit("Private or literal-IP hosts are not accepted.")
    if action == "add":
        if any(x.get("url") == url for x in data["feeds"]):
            raise SystemExit("This feed URL is already registered.")
        data["feeds"].append({"name": name, "url": url})
    else:
        data["feeds"] = [x for x in data["feeds"] if x.get("name", "").lower() != name.lower() and x.get("url") != url]

path.parent.mkdir(parents=True, exist_ok=True)
path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
print(f"Updated source registry: {len(data['channels'])} custom Telegram channels, {len(data['feeds'])} custom feeds.")
