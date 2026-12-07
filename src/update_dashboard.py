#!/usr/bin/env python3
"""Render a compact dashboard from generated collection and test reports."""
from __future__ import annotations

import html
import json
from pathlib import Path

PUBLIC = Path("public")
PROTOCOLS = ("vless", "vmess", "trojan", "ss", "ssr", "hysteria", "hysteria2", "tuic", "wireguard", "socks")


def load_json(name: str) -> dict:
    path = PUBLIC / name
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}


def link(name: str, label: str, count: int | None = None) -> str:
    suffix = f" <small>({count})</small>" if count is not None else ""
    return f'<a href="{html.escape(name, quote=True)}">{html.escape(label)}{suffix}</a>'


def main() -> None:
    health = load_json("health.json")
    connectivity = load_json("tested.json")
    speed = load_json("speedtest.json")
    protocol_counts = health.get("protocol_counts", {})
    speed_counts = speed.get("protocol_counts", {})
    total = int(health.get("total_unique_structurally_valid", 0))
    sources = health.get("sources", [])
    updated = html.escape(str(health.get("generated_at", "unknown")))
    conn_time = html.escape(str(connectivity.get("tested_at", "not run")))
    speed_time = html.escape(str(speed.get("tested_at", "not run")))

    protocol_rows = "".join(
        f"<tr><td>{p.upper()}</td><td>{int(protocol_counts.get(p, 0))}</td>"
        f"<td>{int(connectivity.get('protocol_counts', {}).get(p, 0))}</td>"
        f"<td>{int(speed_counts.get(p, 0))}</td></tr>"
        for p in PROTOCOLS
    )
    source_names = " · ".join(html.escape(str(name)) for name in sources)
    speed_links = "".join(
        link(f"top-{p}.txt", f"Top {p.upper()}", int(speed_counts.get(p, 0)))
        for p in PROTOCOLS if int(speed_counts.get(p, 0)) > 0
    )
    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HamyarVPNProxy · Live dashboard</title>
<style>
:root{{color-scheme:dark;--bg:#0b1220;--panel:#131e30;--muted:#9aabc2;--line:#26364d;--link:#7dd3fc}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:#e7eef8;font:15px/1.65 system-ui,sans-serif}}
main{{max-width:980px;margin:36px auto;padding:0 18px}}h1{{font-size:clamp(26px,5vw,38px);margin:0}}
h2{{font-size:20px;margin:26px 0 10px}}p,.muted{{color:var(--muted)}}a{{color:var(--link);text-decoration:none}}
a:hover{{text-decoration:underline}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:22px 0}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px}}
.value{{font-size:27px;font-weight:700;display:block}}small{{color:var(--muted)}}
.links{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:8px}}
.links a{{background:var(--panel);padding:10px 12px;border-radius:9px;border:1px solid var(--line)}}
table{{width:100%;border-collapse:collapse;background:var(--panel);border-radius:12px;overflow:hidden}}
th,td{{padding:9px 12px;text-align:left;border-bottom:1px solid var(--line)}}th{{color:var(--muted)}}
.note{{font-size:13px;color:var(--muted);margin-top:22px}}
</style></head>
<body><main>
<h1>HamyarVPNProxy</h1>
<p>آمار از خروجی واقعی جمع‌آوری و تست ساخته می‌شود؛ تست‌ها ساب اصلی را فیلتر یا بازنویسی نمی‌کنند.</p>
<div class="grid">
<div class="card"><small>کانفیگ ساختاری معتبر</small><span class="value">{total}</span></div>
<div class="card"><small>تست اتصال موفق</small><span class="value">{int(connectivity.get("passed_count", 0))}</span></div>
<div class="card"><small>تست سرعت واقعی موفق</small><span class="value">{int(speed.get("passed_count", 0))}</span></div>
<div class="card"><small>سرعت ۵ مگابیت یا بیشتر</small><span class="value">{int(speed.get("fast_count", 0))}</span></div>
<div class="card"><small>منابع پیکربندی‌شده</small><span class="value">{len(sources)}</span></div>
</div>
<h2>ساب‌های اصلی (بدون فیلتر تست)</h2><div class="links">
{link("all.txt","همه پروتکل‌ها · Base64",len(read_count("all.txt")))}
{link("all-plain.txt","همه پروتکل‌ها · متن ساده",len(read_count("all-plain.txt")))}
{link("all-no-ss.txt","همه به‌جز Shadowsocks",len(read_count("all-no-ss.txt")))}
{link("clash.yaml","Clash / Mihomo")}
{link("singbox.json","Sing-box")}
</div>
<h2>گزارش تست‌ها</h2><div class="links">
{link("tested.txt","اتصال‌سنجی · Base64",int(connectivity.get("passed_count",0)))}
{link("tested-plain.txt","اتصال‌سنجی · متن ساده")}
{link("tested.json","گزارش اتصال")}
{link("speedtest.txt","تست سرعت واقعی · Base64",int(speed.get("passed_count",0)))}
{link("speedtest-plain.txt","تست سرعت واقعی · متن ساده")}
{link("speedtest.json","گزارش سرعت")}
{link("fast.txt","سریع‌تر از ۵ Mbps",int(speed.get("fast_count",0)))}
{link("top10.txt","۱۰ کانفیگ برتر")}
{link("top25.txt","۲۵ کانفیگ برتر")}
</div>
<h2>تفکیک پروتکل</h2><table><thead><tr><th>پروتکل</th><th>جمع‌آوری‌شده</th><th>اتصال موفق</th><th>سرعت‌سنجی موفق</th></tr></thead><tbody>{protocol_rows}</tbody></table>
<h2>رتبه‌بندی سرعت بر اساس پروتکل</h2><div class="links">{speed_links}</div>
<h2>منابع</h2><p>{source_names}</p>
<p class="note">آخرین جمع‌آوری: {updated}<br>آخرین تست اتصال: {conn_time}<br>آخرین تست سرعت: {speed_time}<br>سرعت‌ها روی GitHub-hosted runner اندازه‌گیری شده‌اند و معادل سرعت همراه اول، ایرانسل، مخابرات یا اینترنت محل کاربر نیستند. تست سرعت سه دانلود واقعی از داخل تونل هر کانفیگ انجام می‌دهد.</p>
</main></body></html>"""
    (PUBLIC / "index.html").write_text(html_doc, encoding="utf-8")


def read_count(name: str) -> list[str]:
    path = PUBLIC / name
    if not path.exists():
        return []
    import base64
    raw = path.read_text(encoding="ascii").strip()
    if not raw:
        return []
    try:
        return [x for x in base64.b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8").splitlines() if x.strip()]
    except (ValueError, UnicodeError):
        return []


if __name__ == "__main__":
    main()
