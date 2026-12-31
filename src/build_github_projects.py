#!/usr/bin/env python3
"""Discover VPN/proxy projects from GitHub and publish a Persian JSON catalogue."""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path("public/github-projects.json")
API = "https://api.github.com/search/repositories"
SEARCHES = [
    ("wireguard", "wireguard in:name,description,topics"),
    ("warp", "cloudflare warp in:name,description,topics"),
    ("masque", "masque vpn in:name,description,topics"),
    ("aether", "Aether VPN in:name,description,topics"),
    ("sing-box", "sing-box in:name,description,topics"),
    ("xray", "xray-core in:name,description,topics"),
    ("v2ray", "v2ray in:name,description,topics"),
    ("android", "vpn proxy client android in:name,description,topics"),
    ("android", "android vpn client sing-box in:name,description,topics"),
    ("android", "wireguard android client in:name,description,topics"),
    ("android", "amneziawg android client in:name,description,topics"),
    ("android", "warp masque android vpn in:name,description,topics"),
    ("windows", "vpn proxy client windows in:name,description,topics"),
    ("proxy", "proxy client vpn in:name,description,topics"),
    ("previous", "HacBox OR V4War in:name,description"),
    ("android", "topic:android topic:vpn"),
    ("android", "topic:android topic:proxy"),
    ("android", "topic:android topic:wireguard"),
    ("android", "topic:android topic:sing-box"),
    ("android", "topic:android topic:xray"),
    ("wireguard", "amneziawg in:name,description,readme"),
    ("warp", "cloudflare warp in:readme"),
    ("masque", "masque in:readme"),
    ("sing-box", "sing-box in:readme"),
    ("xray", "xray vless vmess in:readme"),
    ("proxy", "mihomo clash meta proxy in:name,description,topics"),
    ("android", "vpn client android in:readme"),
    ("windows", "vpn client windows in:readme"),
    ("linux", "vpn client linux in:name,description,topics"),
    ("macos", "vpn client macos in:name,description,topics"),
]
CATEGORY_LABELS = {
    "all": "همه پروژه‌ها", "newest": "جدیدترین پروژه‌ها",
    "wireguard": "WireGuard", "warp": "WARP", "masque": "MASQUE", "aether": "Aether",
    "sing-box": "sing-box", "xray": "Xray", "v2ray": "V2Ray",
    "android": "برنامه‌های اندروید", "windows": "برنامه‌های ویندوز",
    "proxy": "ابزارهای پروکسی", "updated": "به‌تازگی به‌روزشده",
    "linux": "لینوکس", "macos": "مک", "ios": "iOS", "desktop": "رایانه",
    "popular": "پروژه‌های محبوب", "previous": "برنامه‌های معرفی‌شده قبلی",
}
TRACKED_PROJECTS = {
    "Leadaxe/LxBox": {"name": "L×Box", "baseline": "2.26.5"},
    "hacrubin/HacBox": {"name": "HacBox", "baseline": "0.2.9.1"},
    "sinamp00/Carbon": {"name": "Carbon 3.0", "baseline": "3.0"},
    "Parsabrg/nebula-vpn": {"name": "Nebula", "baseline": ""},
    "theyusa/V4War": {"name": "V4War", "baseline": ""},
    "throneproj/ThroneForAndroid": {"name": "Throne for Android", "baseline": ""},
    "CluvexStudio/ZedSecure": {"name": "ZedSecure", "baseline": ""},
    "CluvexStudio/Aether": {"name": "Aether", "baseline": "", "categories": ["aether", "warp", "masque", "wireguard"]},
    "scripchenko/pingwin": {"name": "Pingwin", "baseline": ""},
    "yamixdev/Etonify": {"name": "Etonify", "baseline": ""},
    "justVisiting992/WayOut": {"name": "WayOut", "baseline": ""},
    "wgtunnel/android": {"name": "WG Tunnel", "baseline": ""},
    "KaringX/karing": {"name": "Karing", "baseline": "", "categories": ["android", "ios", "desktop"]},
    "barcode-Tm/BarcodeVPN": {"name": "BarcodeVPN", "baseline": "", "categories": ["android"]},
    "Efah-Dev/NextBox-Android": {"name": "NextBox for Android", "baseline": "", "categories": ["android", "sing-box"]},
    "warpgen/varvara": {"name": "Varvara", "baseline": "", "categories": ["android", "warp"]},
    "luciferee6ih/blackdey": {"name": "Blackdey", "baseline": "", "categories": ["android"]},
    "2dust/v2rayNG": {"name": "v2rayNG", "baseline": "", "categories": ["android", "v2ray", "xray"]},
    "2dust/v2rayN": {"name": "v2rayN", "baseline": "", "categories": ["windows", "desktop", "v2ray", "xray"]},
    "hiddify/hiddify-app": {"name": "Hiddify", "baseline": "", "categories": ["android", "ios", "windows", "macos", "linux", "desktop"]},
    "MatsuriDayo/FlClash": {"name": "FlClash", "baseline": "", "categories": ["android", "windows", "macos", "linux", "desktop"]},
    "MetaCubeX/ClashMetaForAndroid": {"name": "Clash Meta for Android", "baseline": "", "categories": ["android", "proxy"]},
    "MatsuriDayo/nekoray": {"name": "nekoray", "baseline": "", "categories": ["windows", "linux", "desktop", "proxy"]},
    "MatsuriDayo/NekoBoxForAndroid": {"name": "NekoBox for Android", "baseline": "", "categories": ["android", "proxy"]},
    "SagerNet/sing-box": {"name": "sing-box", "baseline": "", "categories": ["android", "windows", "macos", "linux", "desktop", "sing-box"]},
    "XTLS/Xray-core": {"name": "Xray-core", "baseline": "", "categories": ["android", "windows", "macos", "linux", "desktop", "xray"]},
}

def get_json(url: str, token: str) -> dict:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "HamyarVPNProxy-GitHub-Discovery"}
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        print(f"GitHub request failed for {url}: {exc}")
        return {}

def latest_release(full_name: str, token: str) -> dict:
    releases = get_json(f"https://api.github.com/repos/{full_name}/releases?per_page=30", token)
    if not isinstance(releases, list):
        releases = []
    release = next((r for r in releases if r.get("tag_name") and not r.get("draft") and not r.get("prerelease")), {})
    if not release.get("tag_name"):
        return {}
    return {
        "version": str(release.get("tag_name", "")),
        "name": str(release.get("name") or release.get("tag_name") or ""),
        "url": str(release.get("html_url", "")),
        "published_at": str(release.get("published_at", "")),
        "prerelease": bool(release.get("prerelease")),
        "draft": bool(release.get("draft")),
    }

LANG_FA = {
    "Python": "پایتون", "Go": "گو", "Rust": "راست", "Kotlin": "کاتلین",
    "Java": "جاوا", "Dart": "دارت", "JavaScript": "جاوااسکریپت",
    "TypeScript": "تایپ‌اسکریپت", "C": "سی", "C++": "سی‌پلاس‌پلاس",
    "C#": "سی‌شارپ", "Swift": "سوئیفت", "Shell": "شل", "HTML": "اچ‌تی‌ام‌ال",
}

def get_repos(query: str, token: str) -> list[dict]:
    params = urllib.parse.urlencode({"q": query + " fork:false", "sort": "updated", "order": "desc", "per_page": 100})
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "HamyarVPNProxy-GitHub-Discovery"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(API + "?" + params, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload.get("items", [])
    except Exception as exc:
        print(f"GitHub search failed for {query!r}: {exc}")
        return []

def categories_for(repo: dict, query_key: str) -> list[str]:
    hay = " ".join([
        str(repo.get("name", "")), str(repo.get("description", "")),
        " ".join(repo.get("topics", []) or []),
    ]).lower()
    categories = set()
    if query_key in CATEGORY_LABELS and query_key not in ("all", "newest", "updated", "popular", "previous"):
        categories.add(query_key)
    checks = {
        "wireguard": ("wireguard", "wire-guard", "amneziawg"),
        "warp": ("warp", "cloudflare"),
        "masque": ("masque",),
        "aether": ("aether",),
        "sing-box": ("sing-box", "singbox", "sagernet"),
        "xray": ("xray", "xray-core"),
        "v2ray": ("v2ray", "vless", "vmess"),
        "android": ("android", "kotlin", "apk"),
        "windows": ("windows", "win32", "win64"),
        "proxy": ("proxy", "socks", "shadowsocks", "mihomo", "clash"),
        "linux": ("linux", "ubuntu", "debian"),
        "macos": ("macos", "mac os", "darwin"),
        "ios": ("ios", "iphone", "ipad"),
        "desktop": ("windows", "linux", "macos", "desktop"),
    }
    for key, words in checks.items():
        if any(word in hay for word in words):
            categories.add(key)
    if query_key == "previous":
        categories.add("previous")
    if not categories:
        categories.add("proxy")
    return sorted(categories)

def persian_summary(repo: dict, categories: list[str]) -> str:
    labels = [CATEGORY_LABELS[c] for c in categories if c in CATEGORY_LABELS]
    name = str(repo.get("name", "")).lower()
    if "hacbox" in name:
        return "پروژه‌ای برای ابزارهای اتصال و مدیریت VPN؛ برای جزئیات نسخه‌ها و روش راه‌اندازی، راهنمای مخزن را ببینید."
    if "v4war" in name:
        return "ابزار مرتبط با ساخت یا مدیریت اتصال VPN؛ سازگاری نسخه و روش استفاده را از مستندات مخزن بررسی کنید."
    if "android" in categories:
        purpose = "برنامه‌ای برای اندروید"
    elif "windows" in categories:
        purpose = "ابزار یا کلاینتی برای ویندوز"
    else:
        purpose = "ابزار متن‌باز شبکه و پراکسی"
    joined = "، ".join(labels[:3]) if labels else "پروکسی"
    return f"{purpose} در حوزه {joined}؛ جزئیات قابلیت‌ها و روش نصب در مخزن اصلی پروژه قرار دارد."

def main() -> None:
    token = os.environ.get("GITHUB_TOKEN", "")
    found: dict[str, tuple[dict, str]] = {}
    for key, query in SEARCHES:
        for repo in get_repos(query, token):
            full_name = repo.get("full_name")
            if not full_name or repo.get("fork"):
                continue
            current = found.get(full_name)
            if current is None or repo.get("updated_at", "") > current[0].get("updated_at", ""):
                found[full_name] = (repo, key)

    # Add previously recommended apps even when repository search misses them.
    for full_name, info in TRACKED_PROJECTS.items():
        repo = get_json(f"https://api.github.com/repos/{full_name}", token)
        if repo.get("full_name"):
            found[full_name] = (repo, "previous")

    now = datetime.now(timezone.utc)
    projects = []
    for repo, query_key in found.values():
        full_name = repo.get("full_name", "")
        created = repo.get("created_at", "")
        pushed = repo.get("pushed_at", "") or repo.get("updated_at", "")
        categories = categories_for(repo, query_key)
        if any(x in repo.get("name", "").lower() for x in ("hacbox", "v4war")):
            categories.append("previous")
        tracked = TRACKED_PROJECTS.get(full_name)
        if tracked:
            categories.extend(tracked.get("categories", []))
        archived = bool(repo.get("archived"))
        try:
            updated_dt = datetime.fromisoformat(pushed.replace("Z", "+00:00"))
            days_since_update = (now - updated_dt).days
        except Exception:
            days_since_update = 9999
        stars = int(repo.get("stargazers_count", 0) or 0)
        if archived:
            quality = "بایگانی‌شده"
        elif stars >= 1000 and days_since_update <= 365:
            quality = "محبوب و فعال"
        elif stars >= 100 and days_since_update <= 730:
            quality = "شناخته‌شده"
        elif days_since_update <= 365:
            quality = "در حال توسعه"
        else:
            quality = "کم‌فعالیت"
        language = repo.get("language") or "مشخص نشده"
        release = latest_release(full_name, token) if tracked else {}
        all_releases = get_json(f"https://api.github.com/repos/{full_name}/releases?per_page=30", token) if tracked else []
        prerelease = next((r for r in all_releases if isinstance(all_releases, list) and r.get("tag_name") and r.get("prerelease") and not r.get("draft")), {}) if isinstance(all_releases, list) else {}
        baseline = tracked.get("baseline", "") if tracked else ""
        current_version = release.get("version", "")
        baseline_clean = baseline.lstrip("vV")
        current_clean = current_version.lstrip("vV")
        has_new_release = bool(baseline_clean and current_clean and baseline_clean != current_clean)
        projects.append({
            "id": repo.get("id"),
            "name": repo.get("name", ""),
            "full_name": repo.get("full_name", ""),
            "url": repo.get("html_url", ""),
            "releases_url": repo.get("html_url", "") + "/releases",
            "description_fa": persian_summary(repo, categories),
            "created_at": created,
            "updated_at": pushed,
            "stars": stars,
            "language": LANG_FA.get(language, language),
            "categories": sorted(set(categories)),
            "archived": archived,
            "quality": quality,
            "default_branch": repo.get("default_branch", "main"),
            "topics": repo.get("topics", []) or [],
            "previously_recommended": bool(tracked),
            "previous_version": baseline,
            "latest_version": current_version,
            "latest_release_name": release.get("name", ""),
            "latest_release_url": release.get("url", repo.get("html_url", "") + "/releases"),
            "latest_release_published_at": release.get("published_at", ""),
            "latest_release_prerelease": release.get("prerelease", False),
            "latest_prerelease_version": str(prerelease.get("tag_name", "")),
            "latest_prerelease_url": str(prerelease.get("html_url", "")),
            "latest_prerelease_published_at": str(prerelease.get("published_at", "")),
            "has_new_release_since_recommendation": has_new_release,
        })
    projects.sort(key=lambda p: (p["stars"], p["updated_at"]), reverse=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "generated_at": now.isoformat(),
        "total": len(projects),
        "categories": CATEGORY_LABELS,
        "projects": projects,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Published {len(projects)} unique GitHub VPN/proxy repositories to {OUT}")

if __name__ == "__main__":
    main()
