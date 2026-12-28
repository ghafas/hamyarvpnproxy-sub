#!/usr/bin/env python3
"""Build Hamyar-owned WARP, WireGuard/AmneziaWG and MASQUE feeds.

Upstream files are treated as untrusted input: text feeds are scheme-filtered,
JSON is parsed before publication, and a failed/empty upstream never replaces a
previously published copy. This mirrors source configurations; it does not
create Cloudflare device registrations or claim that a node is online.
"""
from __future__ import annotations

import html
import ipaddress
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit, urlunsplit
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public" / "warp"
BASE = "https://raw.githubusercontent.com/SeyedNG/proxy/refs/heads/main"
SITE = "https://ghafas.github.io/hamyarvpnproxy-sub"
TIMEOUT = 35

TEXT_SOURCES = {
    "wireguard.txt": ("warp/xray-warp.txt", {"wireguard"}),
    "masque-xray.txt": ("warp/xray-masque.txt", {"masque"}),
    "masque-mahsang.txt": ("warp/masque-mahsang.txt", {"masque"}),
}
JSON_SOURCES = {
    "xray-wireguard.json": "warp/xray-wow.json",
    "xray-masque.json": "warp/masque-xray.json",
    "throne-masque.json": "warp/masque-throne.json",
    "clash-wireguard.json": "warp/clash-warp.json",
    "clash-masque.json": "warp/masque-clash.json",
    "singbox-wireguard.json": "warp/sing-box-warp.json",
    "singbox-masque.json": "warp/masque-singbox.json",
    "singbox-wireguard-iran.json": "warp/sing-box-lx-warp.json",
    "singbox-masque-iran.json": "warp/masque-singbox-lx.json",
}
ZIP_SOURCE = "warp/wg.zip"

def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "HamyarVPNProxy-FeedBuilder/1.0"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}")
        return response.read()

def old_or_remote(relative: str, filename: str) -> bytes | None:
    local = OUT / filename
    if local.exists() and local.stat().st_size:
        return local.read_bytes()
    try:
        return fetch(f"{SITE}/warp/{filename}")
    except Exception:
        return None

def source_bytes(path: str, filename: str) -> bytes | None:
    try:
        data = fetch(f"{BASE}/{path}")
        if not data:
            raise ValueError("empty response")
        return data
    except Exception as exc:
        fallback = old_or_remote(path, filename)
        if fallback:
            print(f"[warn] {path}: using last published {filename} ({exc})")
            return fallback
        print(f"[warn] {path}: unavailable and no previous copy ({exc})")
        return None

def valid_json(data: bytes, filename: str) -> tuple[bytes, int]:
    obj = json.loads(data.decode("utf-8-sig"))
    if not isinstance(obj, (dict, list)):
        raise ValueError(f"{filename}: JSON root must be object or array")
    count = 0
    if isinstance(obj, list):
        count = len(obj)
    else:
        for key in ("endpoints", "outbounds", "proxies"):
            value = obj.get(key)
            if isinstance(value, list):
                count = max(count, len(value))
    if count < 1:
        raise ValueError(f"{filename}: no endpoints/outbounds/proxies found")
    obj = normalize_json_names(obj)
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), count

def normalize_remark(uri: str) -> str:
    """Replace upstream display labels without changing connection parameters."""
    parts = urlsplit(uri)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, "@HamyarVpnProxy"))


def normalize_json_names(value: Any) -> Any:
    """Remove upstream branding from JSON display-name strings."""
    if isinstance(value, dict):
        return {key: normalize_json_names(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_json_names(item) for item in value]
    if isinstance(value, str):
        return value.replace("زن زندگی آزادی", "@HamyarVpnProxy").replace(
            "%D8%B2%D9%86%20%D8%B2%D9%86%D8%AF%DA%AF%DB%8C%20%D8%A2%D8%B2%D8%A7%D8%AF%DB%8C",
            "@HamyarVpnProxy",
        )
    return value


def parse_lines(data: bytes, scheme: str) -> list[str]:
    text = data.decode("utf-8-sig", errors="replace")
    found: list[str] = []
    seen: set[str] = set()
    for raw in text.splitlines():
        line = raw.strip().strip("\ufeff")
        if not line or line.startswith("#") or "://" not in line:
            continue
        if line.split("://", 1)[0].lower() != scheme:
            continue
        if any(ch.isspace() for ch in line):
            continue
        line = normalize_remark(line)
        if line not in seen:
            seen.add(line)
            found.append(line)
    return found

def endpoint_authority(host: str, port: int) -> str:
    """Format an IP endpoint for a URI authority, including bracketed IPv6."""
    ip = ipaddress.ip_address(host)
    return f"[{ip.compressed}]:{port}" if ip.version == 6 else f"{ip.compressed}:{port}"


def build_manual_uris(candidates: list[dict[str, Any]], templates: dict[str, list[str]]) -> dict[str, list[str]]:
    """Reuse protocol URI templates and replace only the endpoint IP:port."""
    output: dict[str, list[str]] = {"WireGuard": [], "MASQUE": []}
    seen: dict[str, set[str]] = {"WireGuard": set(), "MASQUE": set()}
    template_by_protocol = {
        "WireGuard": next(iter(templates.get("wireguard", [])), None),
        "MASQUE": next(iter(templates.get("masque", [])), None),
    }
    for item in candidates:
        protocol = str(item.get("protocol", ""))
        template = template_by_protocol.get(protocol)
        if not template:
            continue
        try:
            host = str(ipaddress.ip_address(str(item["host"])))
            port = int(item["port"])
            if not 1 <= port <= 65535:
                continue
            parts = urlsplit(template)
            expected = "wireguard" if protocol == "WireGuard" else "masque"
            if parts.scheme.lower() != expected:
                continue
            userinfo = parts.netloc.rsplit("@", 1)[0] + "@" if "@" in parts.netloc else ""
            uri = urlunsplit((parts.scheme, userinfo + endpoint_authority(host, port),
                              parts.path, parts.query, "@HamyarVpnProxy"))
        except (KeyError, TypeError, ValueError):
            continue
        if uri not in seen[protocol]:
            seen[protocol].add(uri)
            output[protocol].append(uri)
    return output


def write_file(name: str, data: bytes) -> None:
    target = OUT / name
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(target)

def make_page(manifest: dict[str, Any]) -> str:
    cards = [
        ("aether.txt", "اشتراک Aether", "کانفیگ‌های Aether از منبع رسمی Hiddify؛ شامل MASQUE، WireGuard over MASQUE و MiM. این خروجی مخصوص کلاینت‌های سازگار با Aether است.", "اشتراک متنی"),
        ("wireguard.txt", "اشتراک WireGuard / WARP", "لینک‌های wireguard:// منبع و endpointهای دستی تولیدشده؛ برخی پارامترها مختص کلاینت‌های سازگار با AmneziaWG هستند.", "اشتراک متنی"),
        ("manual-wireguard.txt", "کانفیگ‌های دستی WireGuard", "URIهای تولیدشده از IP:Portهای دستی با قالب WireGuard مرجع؛ اتصال واقعی تضمین‌شده نیست.", "تولید خودکار"),
        ("manual-masque.txt", "کانفیگ‌های دستی MASQUE", "URIهای تولیدشده از IP:Portهای دستی با قالب MASQUE مرجع؛ اتصال واقعی تضمین‌شده نیست.", "تولید خودکار"),
        ("masque.txt", "اشتراک MASQUE", "ترکیب لینک‌های MASQUE موجود، با حذف موارد تکراری.", "اشتراک متنی"),
        ("masque-xray.txt", "MASQUE برای Xray (متنی)", "لینک‌های مستقیم MASQUE از منبع Xray.", "اشتراک متنی"),
        ("masque-mahsang.txt", "MASQUE برای Mahsang", "لینک‌های مستقیم MASQUE با پارامترهای اختصاصی این منبع.", "اشتراک متنی"),
        ("xray-wireguard.json", "WARP برای Xray", "پروفایل JSON مبتنی بر WireGuard.", "JSON"),
        ("xray-masque.json", "MASQUE برای Xray", "پروفایل JSON مخصوص هسته‌ها و نسخه‌های پشتیبان MASQUE.", "JSON"),
        ("throne-masque.json", "MASQUE برای Throne", "ساختار endpoint مناسب نسخه‌های سازگار Throne / sing-box.", "JSON"),
        ("clash-wireguard.json", "WARP برای Clash / Mihomo", "پروفایل Clash با خروجی‌های WireGuard.", "JSON"),
        ("clash-masque.json", "MASQUE برای Clash / Mihomo", "فقط برای بیلدهایی که نوع پراکسی MASQUE را پشتیبانی می‌کنند.", "JSON"),
        ("singbox-wireguard.json", "WARP برای sing-box", "پروفایل sing-box شامل endpointهای WireGuard.", "JSON"),
        ("singbox-masque.json", "MASQUE برای sing-box-lx (غیررسمی)", "این فایل از outbound اختصاصی masque در sing-box-lx استفاده می‌کند و در هسته رسمی sing-box قابل Import نیست؛ برای نسخه سازگار sing-box-lx است.", "JSON"),
        ("singbox-wireguard-iran.json", "WARP + قوانین ایران", "نسخه دارای rule-setهای مسیریابی ایران.", "JSON"),
        ("singbox-masque-iran.json", "MASQUE + قوانین ایران", "نسخه MASQUE با rule-setهای ایران.", "JSON"),
        ("non-iran-endpoints.txt", "Endpointهای WARP با خروجی غیرایرانی", "فهرست IP:Portهایی که تونل واقعی آن‌ها از runner گیت‌هاب خارج از ایران دیده شده؛ بدون انتشار کلید خصوصی.", "IP:Port"),
        ("non-iran-report.json", "گزارش کشور خروجی و سرعت WARP", "گزارش تست تونل واقعی، کشور خروجی، افت بسته و سرعت دانلود اندازه‌گیری‌شده.", "گزارش اسکن"),
    ]
    rows = []
    for filename, title, desc, kind in cards:
        info = manifest.get("files", {}).get(filename)
        if not info or not (OUT / filename).exists():
            continue
        count = info.get("count")
        meta = f"{count} مورد" if count is not None else kind
        rows.append(
            f'<article class="card"><div class="top"><span>{html.escape(kind)}</span>'
            f'<span>{html.escape(meta)}</span></div><h2>{html.escape(title)}</h2>'
            f'<p>{html.escape(desc)}</p><a href="{html.escape(filename)}" target="_blank" rel="noopener">دریافت اشتراک / فایل</a>'
            f'<button type="button" data-share="{html.escape(filename)}">اشتراک‌گذاری با برنامه موردنظر</button>'
            f'<button type="button" data-copy="{html.escape(SITE + "/warp/" + filename)}">کپی لینک</button></article>'
        )
    zip_link = ""
    if (OUT / "amneziawg-awg31.zip").exists():
        zip_link = '<article class="card"><div class="top"><span>ZIP</span><span>بسته نرم‌افزاری</span></div><h2>بسته AWG 3.1</h2><p>فایل ZIP منبع؛ این فایل اشتراک متنی نیست.</p><a href="amneziawg-awg31.zip">دریافت فایل</a></article>'
    updated = manifest.get("updated_at", "نامشخص")
    apps = [
        ("Hiddify", "اندروید، ویندوز، مک و لینوکس؛ واردکردن اشتراک‌های سازگار", "https://github.com/hiddify/hiddify-app/releases/latest"),
        ("v2rayNG", "اندروید؛ اشتراک‌های Xray و لینک‌های استاندارد", "https://github.com/2dust/v2rayNG/releases/latest"),
        ("NekoBox for Android", "اندروید؛ هسته‌های سازگار با Xray و sing-box", "https://github.com/MatsuriDayo/NekoBoxForAndroid/releases/latest"),
        ("Throne", "کلاینت چندسکویی؛ فقط نسخه‌های دارای پشتیبانی پروتکل", "https://github.com/throneproj/Throne/releases/latest"),
        ("AmneziaVPN", "اندروید، ویندوز، مک و لینوکس؛ WireGuard و AmneziaWG", "https://github.com/amnezia-vpn/amnezia-client/releases/latest"),
        ("WG Tunnel", "اندروید؛ پروفایل‌های WireGuard و AmneziaWG سازگار", "https://github.com/zaneschepke/wgtunnel/releases/latest"),
        ("Mihomo Party", "ویندوز، مک و لینوکس؛ پروفایل‌های Clash/Mihomo", "https://github.com/mihomo-party-org/mihomo-party/releases/latest"),
        ("sing-box-lx", "هسته توسعه‌یافته؛ پشتیبانی MASQUE و AmneziaWG در بیلدهای مربوط", "https://github.com/Leadaxe/sing-box-lx/releases"),
        ("Xray-core", "هسته Xray؛ برای MASQUE به نسخه سازگار 26.10 یا جدیدتر نیاز است", "https://github.com/XTLS/Xray-core/releases/latest"),
        ("WarpScout", "ابزار اسکن endpoint و ساخت خروجی برای Xray، sing-box و Mihomo", "https://github.com/vernette/warpscout/releases"),
    ]
    app_cards = "".join(
        f'<article class="card"><div class="top"><span>برنامه / ابزار</span><span>لینک رسمی</span></div>'
        f'<h2>{html.escape(name)}</h2><p>{html.escape(desc)}</p>'
        f'<a href="{html.escape(url)}" target="_blank" rel="noopener">دانلود / مشاهده نسخه‌ها</a></article>'
        for name, desc, url in apps
    )
    return f"""<!doctype html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#101827"><title>اشتراک‌های WARP و MASQUE | همیار VPN</title>
<style>
:root{{color-scheme:dark;--bg:#0b1220;--panel:#121e30;--line:#26364d;--text:#edf4ff;--muted:#a9bad0;--accent:#69d5bd}}
*{{box-sizing:border-box}}body{{margin:0;background:linear-gradient(145deg,#0b1220,#101d31);color:var(--text);font:15px/1.8 system-ui,Tahoma,sans-serif}}
main{{max-width:1080px;margin:auto;padding:28px 18px 56px}}header{{padding:22px;border:1px solid var(--line);border-radius:20px;background:#111d2e}}
h1{{font-size:clamp(23px,4vw,34px);margin:0 0 8px}}header p,.note{{color:var(--muted);margin:6px 0}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(245px,1fr));gap:14px;margin-top:20px}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:17px;display:flex;flex-direction:column;align-items:flex-start}}
.top{{width:100%;display:flex;justify-content:space-between;color:var(--muted);font-size:12px}}h2{{font-size:18px;margin:10px 0 3px}}.card p{{color:var(--muted);font-size:13px;flex:1;margin:4px 0 14px}}
a,button{{border:1px solid #3b6d72;background:#183c43;color:#d9fff6;border-radius:10px;padding:8px 12px;text-decoration:none;font:inherit;cursor:pointer;margin:3px 0}}
button{{background:#23344b;border-color:#3a4d66}}.note{{border-right:3px solid var(--accent);padding:9px 13px;margin-top:18px}}
footer{{color:var(--muted);font-size:12px;margin-top:24px}}
[data-theme="light"]{{color-scheme:light;--bg:#f3f7fb;--panel:#ffffff;--line:#d7e1ec;--text:#17283d;--muted:#586d84;--accent:#087e68}}
[data-theme="light"] body{{background:radial-gradient(ellipse at 90% -15%,#dceef2,transparent 42%),var(--bg);color:var(--text)}}
[data-theme="light"] header{{background:linear-gradient(120deg,#ffffff,#edf5fb);border-color:var(--line)}}
[data-theme="light"] .card{{background:#fff;border-color:var(--line);box-shadow:0 8px 22px #27445d10}}
[data-theme="light"] a{{background:#e8f4f2;color:#075e50;border-color:#b9dcd4}}
[data-theme="light"] button{{background:#edf2f8;color:#20364d;border-color:#cbd8e5}}
[data-theme="light"] .note{{background:#fff8e9;color:#755600;border-right-color:#d6a53a}}
[data-theme="light"] footer{{color:var(--muted)}}
.theme-toggle{{display:inline-flex;align-items:center;gap:7px;margin-top:12px;padding:8px 13px;border:1px solid var(--line);border-radius:11px;background:var(--panel);color:var(--text);font:inherit;cursor:pointer}}
.theme-toggle:focus-visible{{outline:3px solid var(--accent);outline-offset:2px}}

</style></head><body><main>
<header><h1>اشتراک‌های WARP، WireGuard و MASQUE</h1>
<p>اشتراک‌های مستقل همیار برای کلاینت‌های سازگار، با بروزرسانی خودکار.</p>
<p>آخرین بروزرسانی: {html.escape(updated)} UTC</p><button class="theme-toggle" id="theme-toggle" type="button" aria-label="تغییر پوسته">☀️ حالت روشن</button></header>
<div class="grid">{''.join(rows)}{zip_link}</div>
<h2 style="margin-top:30px">برنامه‌ها و ابزارهای موردنیاز</h2>
<p class="note">برای MASQUE و AmneziaWG حتماً نسخه و هسته سازگار را نصب کنید؛ پشتیبانی همه نسخه‌های هر برنامه یکسان نیست.</p>
<div class="grid">{app_cards}</div>
<h2 style="margin-top:30px">اسکنر و افزودن IP دلخواه</h2>
<p class="note">می‌توانی IP یا IP:Port پیدا‌شده با VPN Scout را برای بررسی اولیه ثبت کنی. درخواست از طریق فرم GitHub ثبت و پس از اعتبارسنجی وارد صف بررسی می‌شود.</p>
<div class="grid">
<article class="card"><div class="top"><span>افزودن دستی</span><span>فرم ثبت</span></div><h2>ثبت IP جدید</h2><p>هر بار حداکثر ۱۰ آدرس عمومی؛ پروتکل MASQUE یا WireGuard را مشخص کن.</p><a href="https://github.com/ghafas/hamyarvpnproxy-sub/issues/new?template=warp-endpoint.yml" target="_blank" rel="noopener">افزودن IP برای بررسی</a></article>
<article class="card"><div class="top"><span>گزارش اسکن</span><span>به‌روزرسانی دوره‌ای</span></div><h2>نتیجه بررسی IPها</h2><p>گزارش دسترسی اولیه TCP برای endpointهای MASQUE و وضعیت نیازمند تست برای WireGuard.</p><a href="candidate-scan.json" target="_blank" rel="noopener">مشاهده گزارش اسکن</a></article>
</div>
<div class="note">IPهای دستی ثبت‌شده با قالب URI مرجع همان پروتکل به کانفیگ‌های WireGuard یا MASQUE تبدیل و به اشتراک‌های اصلی اضافه می‌شوند؛ موارد تکراری حذف می‌شوند. این تولید به معنی تأیید اتصال نیست: بازبودن TCP تونل MASQUE را ثابت نمی‌کند و برای WireGuard هم handshake واقعی لازم است. اگر endpoint با کلیدها و پارامترهای قالب سازگار نباشد، کانفیگ متصل نخواهد شد. منابع اصلی upstream حفظ می‌شوند.</div>
<div class="note">توجه: انتشار فایل به معنی سالم یا متصل بودن همه سرورها نیست. WARP به‌تنهایی موقعیت جغرافیایی خروجی را تضمین یا تغییر نمی‌دهد.</div>
<footer>Hamyar VPN · اشتراک‌ها و ابزارهای پیشنهادی · بروزرسانی خودکار</footer>
</main><script>
const themeButton=document.getElementById('theme-toggle');
function applyTheme(theme){{document.documentElement.dataset.theme=theme;document.querySelector('meta[name="theme-color"]')?.setAttribute('content',theme==='light'?'#f3f7fb':'#101827');if(themeButton){{themeButton.textContent=theme==='light'?'🌙 حالت تاریک':'☀️ حالت روشن';themeButton.setAttribute('aria-pressed',String(theme==='light'));}}}}
let savedTheme='dark';try{{savedTheme=localStorage.getItem('hamyar-warp-theme')||'dark';}}catch(e){{}}
applyTheme(savedTheme);
themeButton?.addEventListener('click',()=>{{const next=document.documentElement.dataset.theme==='light'?'dark':'light';applyTheme(next);try{{localStorage.setItem('hamyar-warp-theme',next);}}catch(e){{}});
document.querySelectorAll('[data-copy]').forEach(b=>b.addEventListener('click',async()=>{{
 const value=b.dataset.copy,original=b.textContent;
 try{{
  if(navigator.clipboard&&window.isSecureContext){{await navigator.clipboard.writeText(value);}}
  else{{throw new Error('clipboard-unavailable');}}
  b.textContent='کپی شد';
 }}catch(e){{
  try{{
   const field=document.createElement('textarea');field.value=value;field.setAttribute('readonly','');
   field.style.position='fixed';field.style.opacity='0';field.style.pointerEvents='none';
   document.body.appendChild(field);field.select();field.setSelectionRange(0,field.value.length);
   const copied=document.execCommand('copy');field.remove();
   if(!copied)throw new Error('copy-failed');
   b.textContent='کپی شد';
  }}catch(_){{
   b.textContent='کپی نشد؛ لینک را دستی انتخاب کن';
  }}
 }}
 setTimeout(()=>{{b.textContent=original;}},2500);
}}));
document.querySelectorAll('[data-share]').forEach(b=>b.addEventListener('click',async()=>{{
 const filename=b.dataset.share;
 const url=new URL(filename,location.href).href;
 const original=b.textContent;
 b.disabled=true;b.textContent='در حال آماده‌سازی…';
 try{{
  if(!navigator.share)throw new Error('share-unavailable');
  const response=await fetch(url,{{cache:'no-store'}});
  if(!response.ok)throw new Error('download-failed');
  const blob=await response.blob();
  const mime=filename.toLowerCase().endsWith('.json')?'application/json':'text/plain';
  const file=new File([blob],filename,{{type:mime}});
  if(navigator.canShare&&navigator.canShare({{files:[file]}})){{
   await navigator.share({{title:'Hamyar VPN · '+filename,text:'اشتراک همیار VPN؛ برای واردکردن در برنامه سازگار',files:[file]}});
  }}else{{
   await navigator.share({{title:'Hamyar VPN · '+filename,text:'لینک اشتراک همیار VPN',url}});
  }}
  b.textContent='ارسال شد';
 }}catch(e){{
  if(e.name==='AbortError')b.textContent=original;
  else if(e.message==='share-unavailable'){{try{{await navigator.clipboard.writeText(url);b.textContent='لینک کپی شد';}}catch(_){{b.textContent='اشتراک‌گذاری پشتیبانی نمی‌شود';}}}}
  else{{b.textContent='خطا؛ از دریافت فایل استفاده کن';}}
 }}finally{{b.disabled=false;setTimeout(()=>{{if(b.textContent!=='در حال آماده‌سازی…')b.textContent=original;}},2500);}}
}}));
</script></body></html>"""

def inject_root_link() -> None:
    root_page = ROOT / "public" / "index.html"
    if not root_page.exists():
        return
    text = root_page.read_text(encoding="utf-8")
    start, end = "<!-- HAMYAR-WARP-LINK-START -->", "<!-- HAMYAR-WARP-LINK-END -->"
    text = re.sub(re.escape(start) + r".*?" + re.escape(end), "", text, flags=re.S)
    block = f"""{start}
<div style="margin:18px auto;max-width:1100px;padding:16px;border:1px solid #398a80;border-radius:14px;background:#102b32;color:inherit;text-align:center">
<strong>اشتراک‌های WARP، WireGuard و MASQUE همیار</strong>
<p style="margin:6px 0">لینک‌های مستقل و بروزشونده برای کلاینت‌های سازگار</p>
<a href="warp/" style="display:inline-block;padding:8px 14px;border-radius:9px;background:#1d625c;color:white;text-decoration:none">ورود به اشتراک‌های WARP و MASQUE</a>
<a href="warp/aether.txt" style="display:inline-block;margin:6px;padding:8px 14px;border-radius:9px;background:#244d70;color:white;text-decoration:none">دریافت مستقیم اشتراک Aether</a>
</div>
{end}"""
    if "</body>" in text:
        text = text.replace("</body>", block + "\n</body>", 1)
    else:
        text += block
    root_page.write_text(text, encoding="utf-8")

def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {
        "project": "Hamyar VPN",
        "updated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "files": {},
        "notes": ["Mirrored upstream configurations; no live connectivity guarantee."],
    }

    # Mirror the Hiddify Aether test subscription as a separate feed.
    aether_url = "https://raw.githubusercontent.com/hiddify/hiddify-app/refs/heads/main/test.configs/aether"
    try:
        aether_data = fetch(aether_url)
        aether_lines = []
        seen_aether = set()
        for raw in aether_data.decode("utf-8-sig", errors="replace").splitlines():
            line = raw.strip()
            if not line.lower().startswith("aether://") or any(ch.isspace() for ch in line):
                continue
            if line not in seen_aether:
                seen_aether.add(line)
                aether_lines.append(line)
        if not aether_lines:
            raise ValueError("no valid aether:// entries found")
        write_file("aether.txt", ("\n".join(aether_lines) + "\n").encode("utf-8"))
        manifest["files"]["aether.txt"] = {
            "source_id": "hiddify-aether-test-configs",
            "source_url": aether_url,
            "count": len(aether_lines),
            "format": "Aether URI list",
            "note": "Aether is a Hiddify-specific format; use a compatible client.",
        }
    except Exception as exc:
        print(f"[warn] Aether source unavailable or invalid; preserving previous output ({exc})")
        previous = old_or_remote("aether", "aether.txt")
        if previous:
            write_file("aether.txt", previous)
            count = sum(1 for line in previous.decode("utf-8-sig", errors="replace").splitlines() if line.strip().lower().startswith("aether://"))
            if count:
                manifest["files"]["aether.txt"] = {
                    "source_id": "hiddify-aether-test-configs", "count": count, "format": "Aether URI list"
                }

    text_results: dict[str, list[str]] = {}
    for filename, (path, schemes) in TEXT_SOURCES.items():
        data = source_bytes(path, filename)
        if data is None:
            continue
        scheme = next(iter(schemes))
        lines = parse_lines(data, scheme)
        if not lines:
            print(f"[warn] {filename}: no valid {scheme} URIs; preserving previous output")
            continue
        write_file(filename, ("\n".join(lines) + "\n").encode("utf-8"))
        text_results[filename] = lines
        manifest["files"][filename] = {"source_id": "warp-text-feed", "count": len(lines), "format": "URI list"}

    # Build protocol URIs from manually submitted IP:Port endpoints using
    # the corresponding upstream URI as a credential/parameter template.
    manual_candidates: list[dict[str, Any]] = []
    manual_path = ROOT / "data" / "warp_manual_candidates.json"
    try:
        raw_candidates = json.loads(manual_path.read_text(encoding="utf-8")) if manual_path.exists() else []
        if isinstance(raw_candidates, list):
            manual_candidates = raw_candidates
    except Exception as exc:
        print(f"[warn] cannot read manual WARP candidates: {exc}")

    generated = build_manual_uris(manual_candidates, {
        "wireguard": text_results.get("wireguard.txt", []),
        "masque": text_results.get("masque-xray.txt", []) or text_results.get("masque-mahsang.txt", []),
    })
    for protocol, filename in (("WireGuard", "manual-wireguard.txt"), ("MASQUE", "manual-masque.txt")):
        lines = generated[protocol]
        if lines:
            write_file(filename, ("\n".join(lines) + "\n").encode("utf-8"))
            manifest["files"][filename] = {
                "source_id": "manual-endpoint-template-generation",
                "count": len(lines), "format": "generated URI candidates", "verified": False,
            }

    if generated["WireGuard"]:
        combined_wg = list(dict.fromkeys(text_results.get("wireguard.txt", []) + generated["WireGuard"]))
        write_file("wireguard.txt", ("\n".join(combined_wg) + "\n").encode("utf-8"))
        manifest["files"]["wireguard.txt"] = {
            "source_id": "upstream-plus-manual-template-generation",
            "count": len(combined_wg), "format": "URI list",
        }

    masque_all: list[str] = []
    for filename in ("masque-xray.txt", "masque-mahsang.txt"):
        for line in text_results.get(filename, []):
            if line not in masque_all:
                masque_all.append(line)
    if masque_all:
        write_file("masque.txt", ("\n".join(masque_all) + "\n").encode("utf-8"))
        manifest["files"]["masque.txt"] = {"source_id": "combined-masque-feed", "count": len(masque_all), "format": "URI list"}
    if generated["MASQUE"]:
        masque_all = list(dict.fromkeys(masque_all + generated["MASQUE"]))
        write_file("masque.txt", ("\n".join(masque_all) + "\n").encode("utf-8"))
        manifest["files"]["masque.txt"] = {
            "source_id": "upstream-plus-manual-template-generation",
            "count": len(masque_all), "format": "URI list",
        }

    for filename, path in JSON_SOURCES.items():
        data = source_bytes(path, filename)
        if data is None:
            continue
        try:
            normalized, count = valid_json(data, filename)
        except Exception as exc:
            print(f"[warn] {filename}: invalid upstream JSON ({exc}); preserving previous output")
            continue
        write_file(filename, normalized)
        manifest["files"][filename] = {"source_id": "warp-json-feed", "count": count, "format": "JSON"}

    zip_name = "amneziawg-awg31.zip"
    try:
        data = fetch(f"{BASE}/{ZIP_SOURCE}")
        if data[:2] != b"PK" or len(data) < 100:
            raise ValueError("upstream file is not a valid ZIP archive")
        write_file(zip_name, data)
        manifest["files"][zip_name] = {"source_id": "wireguard-tools-archive", "format": "ZIP"}
    except Exception as exc:
        fallback = old_or_remote(ZIP_SOURCE, zip_name)
        if fallback:
            write_file(zip_name, fallback)
            manifest["files"][zip_name] = {"source_id": "wireguard-tools-archive", "format": "ZIP"}
            print(f"[warn] AWG archive unavailable; retained previous published copy ({exc})")
        else:
            print(f"[warn] AWG archive unavailable ({exc})")

    # Include the latest independently measured non-Iran WARP scan in the page.
    scan_report = OUT / "non-iran-report.json"
    scan_endpoints = OUT / "non-iran-endpoints.txt"
    if scan_report.is_file() and scan_endpoints.is_file():
        try:
            scan_data = json.loads(scan_report.read_text(encoding="utf-8"))
            scan_count = len([
                line for line in scan_endpoints.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ])
            manifest["files"]["non-iran-endpoints.txt"] = {
                "source_id": "warpscout-real-tunnel-scan",
                "count": scan_count,
                "format": "IP:Port list",
            }
            manifest["files"]["non-iran-report.json"] = {
                "source_id": "warpscout-real-tunnel-scan",
                "count": scan_count,
                "format": "JSON report",
                "generated_at": scan_data.get("generated_at"),
            }
        except (OSError, ValueError, TypeError) as exc:
            print(f"[warn] latest non-Iran WARP scan report could not be indexed: {exc}")

    write_file("manifest.json", (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    write_file("index.html", make_page(manifest).encode("utf-8"))
    inject_root_link()
    print(f"[ok] Published {len(manifest['files'])} WARP/WireGuard/MASQUE files to {OUT}")

if __name__ == "__main__":
    main()
