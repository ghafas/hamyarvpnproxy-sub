#!/usr/bin/env python3
"""Render a compact, responsive Persian RTL dashboard from real pipeline reports."""
from __future__ import annotations

import base64
import html
import json
import shutil
from pathlib import Path

from build_subscriptions import make_singbox

PUBLIC = Path("public")
PROTOCOLS = ("vless", "vmess", "trojan", "ss", "ssr", "hysteria", "hysteria2", "tuic", "wireguard", "socks")
PROTOCOL_LABELS = {
    "vless": "VLESS", "vmess": "VMess", "trojan": "Trojan", "ss": "Shadowsocks",
    "ssr": "ShadowsocksR", "hysteria": "Hysteria", "hysteria2": "Hysteria 2",
    "tuic": "TUIC", "wireguard": "WireGuard", "socks": "SOCKS",
}


def load_json(name: str) -> dict:
    path = PUBLIC / name
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (ValueError, OSError):
        return {}


def read_count(name: str) -> int:
    path = PUBLIC / name
    if not path.exists():
        return 0
    try:
        raw = path.read_text(encoding="ascii").strip()
        if not raw:
            return 0
        decoded = base64.b64decode(raw + "=" * (-len(raw) % 4), validate=True).decode("utf-8")
        return sum(1 for line in decoded.splitlines() if line.strip())
    except (ValueError, UnicodeError, OSError):
        return 0


def read_plain_count(name: str) -> int:
    path = PUBLIC / name
    if not path.exists():
        return 0
    try:
        return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    except (OSError, UnicodeError):
        return 0


def link(name: str, label: str, count: int | None = None, hint: str = "") -> str:
    suffix = f'<span class="count">{count:,}</span>' if count is not None else ""
    description = f'<small>{html.escape(hint)}</small>' if hint else ""
    safe_name = html.escape(name, quote=True)
    return (
        f'<div class="link-share-wrap"><a class="link-card" href="{safe_name}">'
        f'<span>{html.escape(label)}</span>{suffix}{description}</a>'
        f'<button type="button" class="qr-share" data-qr-href="{safe_name}" data-qr-title="{html.escape(label, quote=True)}">QR</button></div>'
    )


def main() -> None:
    health = load_json("health.json")
    connectivity = load_json("tested.json")
    speed = load_json("speedtest.json")
    history = load_json("speed-history.json")
    history_count = len(history.get("snapshots", []))
    # Bundle QR generation locally so share codes do not depend on a third-party CDN.
    shutil.copyfile(Path(__file__).with_name("qrcode.min.js"), PUBLIC / "qrcode.min.js")
    # Build the advertised speed-ranked Sing-box profile from nodes that actually
    # passed three real HTTPS download samples. Keep the canonical feed untouched.
    speed_results = [
        item for item in speed.get("results", [])
        if isinstance(item, dict) and isinstance(item.get("uri"), str) and item.get("uri")
    ]
    speed_results.sort(key=lambda item: float(item.get("score", 0) or 0), reverse=True)
    ranked_uris = [item["uri"] for item in speed_results[:10]]
    ranked_nodes = len(ranked_uris)
    if ranked_uris:
        ranked_text, _, _ = make_singbox(ranked_uris, "speed-ranked", {})
        (PUBLIC / "singbox-speed-ranked.json").write_text(ranked_text, encoding="utf-8")
    else:
        (PUBLIC / "singbox-speed-ranked.json").unlink(missing_ok=True)
    protocol_counts = health.get("protocol_counts", {})
    conn_counts = connectivity.get("protocol_counts", {})
    speed_counts = speed.get("protocol_counts", {})
    total = int(health.get("total_unique_structurally_valid", 0))
    conn_total = int(connectivity.get("passed_count", 0))
    speed_total = int(speed.get("passed_count", 0))
    fast_total = int(speed.get("fast_count", 0))
    sources = health.get("sources", [])
    updated = html.escape(str(health.get("generated_at", "هنوز ثبت نشده")))
    conn_time = html.escape(str(connectivity.get("tested_at", "هنوز اجرا نشده")))
    speed_time = html.escape(str(speed.get("tested_at", "هنوز اجرا نشده")))

    protocol_rows = "".join(
        "<tr>"
        f'<td><a href="{html.escape(p + ".txt", quote=True)}">{html.escape(PROTOCOL_LABELS[p])}</a></td>'
        f'<td>{int(protocol_counts.get(p, 0)):,}</td>'
        f'<td>{int(conn_counts.get(p, 0)):,}</td>'
        f'<td>{int(speed_counts.get(p, 0)):,}</td>'
        "</tr>"
        for p in PROTOCOLS
    )
    source_chips = "".join(
        f'<span class="chip">{html.escape(str(source))}</span>' for source in sources
    )
    protocol_speed_links = "".join(
        link(f"top-{p}.txt", f"برترین‌های {PROTOCOL_LABELS[p]}", int(speed_counts.get(p, 0)), "بر اساس سرعت واقعی")
        for p in PROTOCOLS if int(speed_counts.get(p, 0)) > 0
    )
    def client_panel(title: str, description: str, links: str) -> str:
        return (
            '<details class="client-panel">'
            '<summary class="client-summary">'
            '<span class="client-summary-copy">'
            f'<strong>{html.escape(title)}</strong>'
            f'<small>{html.escape(description)}</small>'
            '</span><span class="fold-hint">نمایش لینک‌ها</span>'
            '</summary>'
            f'<div class="grid client-links">{links}</div>'
            '</details>'
        )

    clash_protocols = ("vless", "vmess", "trojan", "ss", "hysteria", "hysteria2", "tuic", "socks")
    clash_links = link("clash.yaml", "پروفایل کامل Clash / Mihomo", hint="فایل YAML آماده افزودن") + "".join(
        link(f"clash-{p}.yaml", PROTOCOL_LABELS[p], hint="پروفایل اختصاصی پروتکل")
        for p in clash_protocols
    )
    singbox_protocols = ("vless", "vmess", "trojan", "ss", "hysteria", "hysteria2", "tuic", "socks")
    singbox_links = link("singbox.json", "پروفایل کامل Sing-box", hint="پیکربندی کامل با انتخاب‌گر خودکار")
    if ranked_nodes:
        singbox_links += link("singbox-speed-ranked.json", "Sing-box با فهرست منتخب سرعت", ranked_nodes, "فهرست محدودشده با تست دانلود؛ انتخاب نهایی بر اساس تأخیر")
    singbox_links += link("singbox-no-ss.json", "Sing-box بدون Shadowsocks", hint="نسخه جایگزین") + "".join(
        link(f"singbox-{p}.json", PROTOCOL_LABELS[p], hint="پروفایل اختصاصی پروتکل")
        for p in singbox_protocols
    )
    xray_protocols = ("vless", "vmess", "trojan", "ss")
    xray_links = (
        link("xray.txt", "اشتراک مخصوص Xray · Base64", read_count("xray.txt"), "فقط پروتکل‌های قابل استفاده در Xray-core")
        + link("xray-plain.txt", "اشتراک مخصوص Xray · متن ساده", read_plain_count("xray-plain.txt"))
        + "".join(
            link(f"{p}.txt", f"{PROTOCOL_LABELS[p]} · Base64", read_count(f"{p}.txt"))
            + link(f"{p}-plain.txt", f"{PROTOCOL_LABELS[p]} · متن ساده", read_plain_count(f"{p}-plain.txt"))
            for p in xray_protocols
        )
        + link("xray-iran-routing.json", "قوانین مسیریابی ایران", hint="افزودنی جداگانه برای Xray / v2ray")
    )
    vpn_gate_data = load_json("vpn-gate/servers.json")
    vpn_gate_count = int(vpn_gate_data.get("count", 0) or 0)
    vpn_gate_servers = vpn_gate_data.get("servers", []) if isinstance(vpn_gate_data.get("servers", []), list) else []
    vpn_gate_profile_links = "".join(
        link(
            f"vpn-gate/profiles/{index:04d}-{(server.get('country') or 'XX')}-{(server.get('ip') or '').replace('.', '-')}.ovpn",
            f"{server.get('country_name') or server.get('country') or 'VPN Gate'} · {server.get('ip') or 'سرور'}",
            hint=f"OpenVPN · پینگ اعلامی: {server.get('ping_ms', 0)} ms"
        )
        for index, server in enumerate(vpn_gate_servers[:30], start=1)
        if isinstance(server, dict) and server.get("ip")
    )
    vpn_gate_links = (
        link("vpn-gate-profiles.zip", "دریافت همه پروفایل‌های VPN Gate (ZIP)", vpn_gate_count,
             "دانلود همه فایل‌های مستقل .ovpn برای OpenVPN")
        + link("vpn-gate/servers.json", "مشاهده مشخصات سرورها", vpn_gate_count,
               "فهرست اطلاعات سرورها؛ این لینک ساب قابل افزودن به کلاینت نیست")
        + vpn_gate_profile_links
    )
    generic_links = (
        link("all.txt", "همه پروتکل‌ها · Base64", read_count("all.txt"), "ساب ترکیبی چندپروتکلی")
        + link("all-plain.txt", "همه پروتکل‌ها · متن ساده", read_plain_count("all-plain.txt"))
        + link("all-no-ss.txt", "بدون Shadowsocks · Base64", read_count("all-no-ss.txt"))
        + link("all-no-ss-plain.txt", "بدون Shadowsocks · متن ساده", read_plain_count("all-no-ss-plain.txt"))
    )
    client_sections = (
        '<div class="client-grid">'
        + client_panel("Clash / Mihomo", "فایل کامل و خروجی جداگانه برای هر پروتکل", clash_links)
        + client_panel("Sing-box", "فایل JSON کامل و فایل‌های اختصاصی هر پروتکل", singbox_links)
        + client_panel("Xray / v2ray", "فقط لینک‌های VLESS، VMess، Trojan و Shadowsocks", xray_links)
        + client_panel("Surfboard", "پروفایل اختصاصی Surge؛ فقط پروتکل‌ها و روش‌های انتقال سازگار",
            link("surfboard:///install-config?url=https%3A%2F%2Fghafas.github.io%2Fhamyarvpnproxy-sub%2Fsurfboard.conf", "افزودن مستقیم به Surfboard", hint="باز کردن لینک در برنامه و وارد کردن پروفایل"))
        + client_panel("دانلود فایل Surfboard", "اگر لینک مستقیم در نسخه برنامه شما باز نشد، فایل را جداگانه وارد کنید.",
            link("surfboard.conf", "دریافت فایل surfboard.conf", hint="Profiles ← + ← Import from URL یا وارد کردن فایل دانلودشده"))
        + '</div>'
    )
    def app_card(name: str, description: str, repo_url: str, releases_url: str) -> str:
        # Use the repository owner's GitHub avatar as a stable project/maintainer icon.
        owner = repo_url.rstrip("/").split("/")[-2]
        icon_url = f"https://github.com/{owner}.png?size=96"
        return (
            '<article class="app-card">'
            '<div class="app-card-heading">'
            f'<img class="app-icon" src="{html.escape(icon_url, quote=True)}" alt="آیکن {html.escape(name, quote=True)}" loading="lazy" decoding="async">'
            f'<b>{html.escape(name)}</b>'
            '</div>'
            f'<p>{html.escape(description)}</p>'
            '<div class="app-actions">'
            f'<a href="{html.escape(repo_url, quote=True)}" target="_blank" rel="noopener">مخزن GitHub</a>'
            f'<a href="{html.escape(releases_url, quote=True)}" target="_blank" rel="noopener">دانلود / Releases</a>'
            '</div></article>'
        )

    android_apps = "".join([
        app_card("v2rayNG", "گزینه مناسب برای ساب Xray شامل VLESS، VMess، Trojan و Shadowsocks.", "https://github.com/2dust/v2rayNG", "https://github.com/2dust/v2rayNG/releases"),
        app_card("Hiddify", "کلاینت ساده و چندسکویی؛ از فرمت‌های V2Ray، Clash و Sing-box پشتیبانی می‌کند.", "https://github.com/hiddify/hiddify-app", "https://github.com/hiddify/hiddify-app/releases"),
        app_card("ArasClient", "کلاینت اندرویدی مبتنی بر Xray با امکانات پیشرفته مدیریت و آزمایش اتصال؛ سازگاری هر پروتکل را جداگانه بررسی کنید.", "https://github.com/ArasTey/ArasClient", "https://github.com/ArasTey/ArasClient/releases"),
        app_card("Happ", "کلاینت اندرویدی برای مدیریت اشتراک‌ها و اتصال‌های پراکسی؛ سازگاری فرمت‌ها و پروتکل‌ها را هنگام تست بررسی کنید.", "https://github.com/Happ-proxy/happ-android", "https://github.com/Happ-proxy/happ-android/releases"),
        app_card("sing-box for Android", "کلاینت رسمی Sing-box؛ مناسب فایل JSON همیار.", "https://github.com/SagerNet/sing-box-for-android", "https://github.com/SagerNet/sing-box/releases"),
        app_card("Clash Meta for Android", "برای دریافت فایل clash.yaml و پروفایل‌های Mihomo.", "https://github.com/MetaCubeX/ClashMetaForAndroid", "https://github.com/MetaCubeX/ClashMetaForAndroid/releases"),
        app_card("FlClash", "کلاینت چندسکویی مبتنی بر Mihomo با رابط کاربری ساده.", "https://github.com/chen08209/FlClash", "https://github.com/chen08209/FlClash/releases"),
        app_card("Karing", "کلاینت چندسکویی با پشتیبانی از پروفایل‌ها و قوانین مسیریابی.", "https://github.com/KaringX/karing", "https://github.com/KaringX/karing/releases"),
        app_card("Exclave", "کلاینت اندرویدی مبتنی بر هسته‌های پراکسی؛ گزینه جایگزین برای کاربران حرفه‌ای.", "https://github.com/ExclaveNetwork/Exclave", "https://github.com/ExclaveNetwork/Exclave/releases"),
        app_card("Surfboard", "کلاینت اندرویدی با فرمت Surge؛ مناسب پروفایل اختصاصی surfboard.conf همیار.", "https://github.com/getsurfboard/surfboard", "https://github.com/getsurfboard/surfboard/releases"),
    ])
    desktop_apps = "".join([
        app_card("v2rayN", "کلاینت ویندوز برای اشتراک‌های VLESS، VMess، Trojan و موارد سازگار.", "https://github.com/2dust/v2rayN", "https://github.com/2dust/v2rayN/releases"),
        app_card("Clash Verge Rev", "رابط دسکتاپ برای پروفایل‌های Clash / Mihomo در ویندوز، macOS و لینوکس.", "https://github.com/clash-verge-rev/clash-verge-rev", "https://github.com/clash-verge-rev/clash-verge-rev/releases"),
        app_card("Hiddify", "نسخه دسکتاپ چندسکویی با پشتیبانی از چند قالب اشتراک.", "https://github.com/hiddify/hiddify-app", "https://github.com/hiddify/hiddify-app/releases"),
        app_card("FlClash", "کلاینت مبتنی بر Mihomo برای دسکتاپ و موبایل.", "https://github.com/chen08209/FlClash", "https://github.com/chen08209/FlClash/releases"),
        app_card("Karing", "کلاینت چندسکویی برای مدیریت پروفایل و مسیریابی.", "https://github.com/KaringX/karing", "https://github.com/KaringX/karing/releases"),
    ])
    app_sections = (
        '<div class="app-groups">'
        '<section class="app-group"><h3>اندروید</h3><p class="app-note">برای گوشی و تبلت؛ لینک دانلود رسمی از بخش Releases هر پروژه.</p><div class="app-grid">'
        + android_apps +
        '</div></section>'
        '<section class="app-group"><h3>ویندوز، macOS و لینوکس</h3><p class="app-note">بر اساس سیستم‌عامل، فایل نصب مناسب را از صفحه انتشار انتخاب کنید.</p><div class="app-grid">'
        + desktop_apps +
        '</div></section>'
        '</div>'
    )

    github_projects_section = """
<section class="section" id="github-discovery">
 <div class="section-head"><h2>پروژه‌های تازه VPN و پروکسی در GitHub</h2><span class="section-note" id="gh-updated">فهرست در حال بارگذاری…</span></div>
 <div class="gh-controls">
  <label class="gh-field">دسته‌بندی
   <select id="gh-category">
    <option value="all">همه پروژه‌ها</option><option value="newest">جدیدترین پروژه‌ها</option>
    <option value="wireguard">WireGuard</option><option value="warp">WARP</option><option value="masque">MASQUE</option><option value="aether">Aether</option>
    <option value="sing-box">sing-box</option><option value="xray">Xray</option><option value="v2ray">V2Ray</option>
    <option value="android">برنامه‌های اندروید</option><option value="windows">برنامه‌های ویندوز</option>
    <option value="proxy">ابزارهای پروکسی</option><option value="updated">به‌تازگی به‌روزشده</option>
    <option value="popular">پروژه‌های محبوب</option><option value="previous">برنامه‌های معرفی‌شده قبلی</option>
   </select>
  </label>
  <label class="gh-field gh-search-field">جست‌وجو
   <input id="gh-search" type="search" placeholder="نام پروژه یا موضوع…">
  </label>
  <label class="gh-field">مرتب‌سازی
   <select id="gh-sort"><option value="popular">محبوب‌ترین</option><option value="newest">جدیدترین</option><option value="updated">آخرین به‌روزرسانی</option></select>
  </label>
  <label class="gh-field">تعداد در هر صفحه
   <select id="gh-page-size"><option value="15" selected>۱۵ مورد</option><option value="30">۳۰ مورد</option><option value="50">۵۰ مورد</option><option value="100">۱۰۰ مورد</option></select>
  </label>
  <button type="button" id="gh-refresh" class="gh-refresh">بارگذاری دوباره</button>
 </div>
 <p class="section-note" id="gh-status" aria-live="polite">در حال دریافت فهرست پروژه‌ها…</p>
 <div class="gh-grid" id="gh-projects"></div>
 <div class="gh-pagination" id="gh-pagination" aria-label="صفحه‌بندی پروژه‌ها"><button type="button" id="gh-prev" disabled>صفحه قبل</button><span id="gh-page-info">صفحه ۱ از ۱</span><button type="button" id="gh-next" disabled>صفحه بعد</button></div>
</section>
"""

    test_links = "".join([
        link("tested.txt", "اتصال‌سنجی · Base64", conn_total),
        link("tested-plain.txt", "اتصال‌سنجی · متن ساده"),
        link("tested.json", "گزارش جزئیات اتصال"),
        link("speedtest.txt", "تست سرعت · Base64", speed_total),
        link("speedtest-plain.txt", "تست سرعت · متن ساده"),
        link("speedtest.json", "گزارش جزئیات سرعت"),
        link("speed-history.json", f"تاریخچه کیفیت · {history_count} نوبت"),
        link("fast.txt", "سریع‌تر از ۵ مگابیت", fast_total),
        link("top10.txt", "۱۰ کانفیگ برتر"),
        link("top25.txt", "۲۵ کانفیگ برتر"),
    ])

    # Publish the GitHub project catalogue on its own lightweight page.
    github_script = r"""(function(){{
  const category = document.getElementById("gh-category");
  const search = document.getElementById("gh-search");
  const sort = document.getElementById("gh-sort");
  const list = document.getElementById("gh-projects");
  const status = document.getElementById("gh-status");
  const updated = document.getElementById("gh-updated");
  const refresh = document.getElementById("gh-refresh");
  const pageSizeSelect = document.getElementById("gh-page-size");
  const pagination = document.getElementById("gh-pagination");
  const prevButton = document.getElementById("gh-prev");
  const nextButton = document.getElementById("gh-next");
  const pageInfo = document.getElementById("gh-page-info");
  let currentPage = 1;
  let projects = [];
  const changedSinceLastVisit = new Set();
  const labels = {{wireguard:"WireGuard",warp:"WARP",masque:"MASQUE",aether:"Aether","sing-box":"sing-box",xray:"Xray",v2ray:"V2Ray",android:"اندروید",windows:"ویندوز",proxy:"پروکسی",previous:"معرفی‌شده قبلی"}};
  function dateText(value) {{
    if (!value) return "نامشخص";
    const d = new Date(value);
    return Number.isNaN(d.getTime()) ? "نامشخص" : new Intl.DateTimeFormat("fa-IR",{{dateStyle:"medium"}}).format(d);
  }}
  function render() {{
    const selected = category.value;
    const q = search.value.trim().toLocaleLowerCase();
    let rows = projects.filter(p => {{
      const matchCategory = selected === "all" || selected === "newest" || selected === "updated" || selected === "popular" || (p.categories || []).includes(selected);
      const hay = [p.name,p.full_name,p.description_fa,(p.categories || []).join(" "), (p.topics || []).join(" ")].join(" ").toLocaleLowerCase();
      return matchCategory && (!q || hay.includes(q));
    }});
    const order = selected === "newest" ? "newest" : selected === "updated" ? "updated" : selected === "popular" ? "popular" : sort.value;
    rows.sort((a,b) => order === "newest" ? String(b.created_at).localeCompare(String(a.created_at)) : order === "updated" ? String(b.updated_at).localeCompare(String(a.updated_at)) : Number(b.stars||0)-Number(a.stars||0));
    const pageSize = Math.max(1, Number(pageSizeSelect.value) || 15);
    const pageCount = Math.max(1, Math.ceil(rows.length / pageSize));
    currentPage = Math.min(Math.max(1, currentPage), pageCount);
    const pageRows = rows.slice((currentPage - 1) * pageSize, currentPage * pageSize);
    list.replaceChildren();
    pageRows.forEach(p => {{
      const card = document.createElement("article"); card.className = "gh-card";
      const head = document.createElement("div"); head.className = "gh-card-head";
      const title = document.createElement("h3"); title.textContent = p.name || p.full_name;
      const owner = document.createElement("span"); owner.className = "gh-owner"; owner.textContent = p.full_name || "";
      head.append(title,owner); card.append(head);
      const desc = document.createElement("p"); desc.className = "gh-desc"; desc.textContent = p.description_fa || "اطلاعات تکمیلی در مخزن اصلی پروژه موجود است."; card.append(desc);
      const tags = document.createElement("div"); tags.className = "gh-tags";
      (p.categories || []).forEach(c => {{ if(labels[c]) {{ const t=document.createElement("span");t.className="gh-tag";t.textContent=labels[c];tags.append(t); }} }});
      if(tags.childElementCount) card.append(tags);
      const meta = document.createElement("div"); meta.className = "gh-meta";
      [["★ " + Number(p.stars||0).toLocaleString("fa-IR") + " ستاره"],["زبان: " + (p.language || "مشخص نشده")],["ایجاد: " + dateText(p.created_at)],["آخرین فعالیت: " + dateText(p.updated_at)]].forEach(v => {{ const s=document.createElement("span");s.textContent=v[0];meta.append(s); }});
      card.append(meta);
      const quality = document.createElement("div"); quality.className = "gh-quality"; quality.textContent = p.quality || "وضعیت نامشخص"; card.append(quality);
      if (p.previously_recommended) {{
        const prev = document.createElement("span"); prev.className = "gh-prev-badge"; prev.textContent = "قبلاً معرفی شده"; card.append(prev);
      }}
      if (p.latest_version) {{
        const release = document.createElement("div"); release.className = "gh-release";
        const label = document.createElement("strong"); label.textContent = "آخرین نسخه رسمی: ";
        const version = document.createElement("span"); version.textContent = p.latest_version;
        release.append(label, version);
        if (p.latest_release_published_at) {{
          const date = document.createElement("span"); date.textContent = " · انتشار: " + dateText(p.latest_release_published_at); release.append(date);
        }}
        if (p.has_new_release_since_recommendation || changedSinceLastVisit.has(p.full_name)) {{
          const badge = document.createElement("span"); badge.className = "gh-new-badge"; badge.textContent = "نسخه جدید";
          release.append(badge);
        }}
        card.append(release);
      }} else if (p.previously_recommended) {{
        const release = document.createElement("div"); release.className = "gh-release"; release.textContent = "نسخه رسمی در بخش Releases گیت‌هاب ثبت نشده یا قابل دریافت نیست."; card.append(release);
      }}
      if (p.latest_prerelease_version) {{
        const preview = document.createElement("div"); preview.className = "gh-release";
        const label = document.createElement("strong"); label.textContent = "آخرین پیش‌انتشار (آزمایشی): ";
        const version = document.createElement("span"); version.textContent = p.latest_prerelease_version;
        preview.append(label, version);
        if (p.latest_prerelease_published_at) {{ const date = document.createElement("span"); date.textContent = " · انتشار: " + dateText(p.latest_prerelease_published_at); preview.append(date); }}
        if (p.latest_prerelease_url) {{ const link = document.createElement("a"); link.href = p.latest_prerelease_url; link.target = "_blank"; link.rel = "noopener noreferrer"; link.textContent = "مشاهده نسخه آزمایشی"; link.style.marginInlineStart = "8px"; preview.append(link); }}
        card.append(preview);
      }}
      const actions = document.createElement("div"); actions.className = "gh-actions";
      [[p.url,"مخزن GitHub"],[p.releases_url,"دریافت / نسخه‌ها"]].forEach(pair => {{
        if (!pair[0]) return; const a=document.createElement("a");a.href=pair[0];a.target="_blank";a.rel="noopener noreferrer";a.textContent=pair[1];actions.append(a);
      }});
      card.append(actions); list.append(card);
    }});
    status.textContent = rows.length.toLocaleString("fa-IR") + " پروژه پیدا شد؛ نمایش " + pageRows.length.toLocaleString("fa-IR") + " مورد در این صفحه.";
    pageInfo.textContent = "صفحه " + currentPage.toLocaleString("fa-IR") + " از " + pageCount.toLocaleString("fa-IR");
    prevButton.disabled = currentPage <= 1;
    nextButton.disabled = currentPage >= pageCount;
    pagination.hidden = rows.length <= pageSize;
    if (!rows.length) status.textContent = "موردی با این فیلتر پیدا نشد. دسته‌بندی یا عبارت جست‌وجو را تغییر دهید.";
  }}
  async function load() {{
    refresh.disabled = true; refresh.textContent = "در حال دریافت…";
    status.textContent = "در حال دریافت تازه‌ترین فهرست از GitHub…";
    try {{
      const response = await fetch("github-projects.json?cache=" + Date.now(),{{cache:"no-store"}});
      if (!response.ok) throw new Error("catalogue unavailable");
      const data = await response.json();
      projects = Array.isArray(data.projects) ? data.projects : [];
      changedSinceLastVisit.clear();
      projects.forEach(p => {{
        if (!p.previously_recommended || !p.latest_version || !p.full_name) return;
        const key = "hamyar-release-seen:" + p.full_name;
        try {{
          const seen = localStorage.getItem(key);
          if (seen && seen !== p.latest_version) changedSinceLastVisit.add(p.full_name);
          localStorage.setItem(key, p.latest_version);
        }} catch (_) {{}}
      }});
      updated.textContent = "آخرین گردآوری: " + dateText(data.generated_at) + " · " + projects.length.toLocaleString("fa-IR") + " پروژه";
      render();
    }} catch (_) {{
      status.textContent = "فهرست فعلاً در دسترس نیست؛ پس از اجرای موفق گردش‌کار GitHub Actions دوباره تلاش کنید.";
      list.replaceChildren();
    }} finally {{
      refresh.disabled = false; refresh.textContent = "بارگذاری دوباره";
    }}
  }}
  [category,search,sort].forEach(el => el.addEventListener("input",() => {{ currentPage = 1; render(); }}));
  pageSizeSelect.addEventListener("change",() => {{ currentPage = 1; render(); }});
  prevButton.addEventListener("click",() => {{ if (currentPage > 1) {{ currentPage--; render(); list.scrollIntoView({{behavior:"smooth",block:"start"}}); }} }});
  nextButton.addEventListener("click",() => {{ currentPage++; render(); list.scrollIntoView({{behavior:"smooth",block:"start"}}); }});
  refresh.addEventListener("click",load);
  load();
 }})();""".replace("{{", "{").replace("}}", "}")
    github_script = github_script.replace('\\"', '"').replace('fetch("github-projects.json?', 'fetch("../github-projects.json?')
    github_styles = r"""
:root{color-scheme:dark;--bg:#0b1220;--panel:#142238;--panel2:#1a2c44;--text:#e8eef8;--muted:#9aabc1;--line:#2b405a;--link:#7dd3fc}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 85% -15%,#173653 0,transparent 42%),var(--bg);color:var(--text);font-family:Vazirmatn,Tahoma,Arial,sans-serif;line-height:1.7}
main{width:min(1120px,calc(100% - 28px));margin:22px auto 40px}header{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;background:linear-gradient(120deg,#172b45,#102033);border:1px solid var(--line);border-radius:20px;padding:18px 22px}
h1{font-size:clamp(20px,4vw,27px);margin:0}.subtitle{margin:2px 0 0;color:var(--muted);font-size:12px}.brand{display:flex;align-items:center;gap:12px}.logo{display:grid;place-items:center;width:44px;height:44px;border-radius:14px;background:#0e7490;color:white;font-weight:900;font-size:23px}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}.main-nav{position:sticky;top:7px;z-index:10;display:flex;gap:7px;overflow-x:auto;margin:12px 0;padding:8px;background:#101d30ed;border:1px solid var(--line);border-radius:14px}.main-nav a{white-space:nowrap;padding:7px 13px;border-radius:9px;font-size:12px;font-weight:700}.main-nav a:first-child{background:#0e7490;color:white}
.section{margin-top:18px;padding:18px;background:linear-gradient(145deg,#122137,#0e1929);border:1px solid var(--line);border-radius:20px}.section-head{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}.section-head h2{font-size:19px;margin:0}.section-note{font-size:11px;color:var(--muted)}
.gh-controls{display:grid;grid-template-columns:1.2fr 2fr 1.2fr auto;gap:9px;align-items:end;background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:12px;margin:12px 0}.gh-field{display:grid;gap:5px;color:var(--muted);font-size:11px;min-width:0}.gh-field select,.gh-field input{width:100%;min-width:0;font:inherit;font-size:12px;color:var(--text);background:var(--panel);border:1px solid var(--line);border-radius:9px;padding:9px 10px}.gh-refresh{font:inherit;font-size:12px;font-weight:700;color:#fff;background:#075985;border:1px solid #0e7490;border-radius:9px;padding:9px 13px;cursor:pointer;white-space:nowrap}
.gh-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px}.gh-pagination{display:flex;justify-content:center;align-items:center;gap:14px;margin:18px 0 4px}.gh-pagination button{font:inherit;font-size:12px;color:var(--text);background:var(--panel2);border:1px solid var(--line);border-radius:9px;padding:8px 14px;cursor:pointer}.gh-pagination button:disabled{opacity:.4;cursor:not-allowed}.gh-pagination span{font-size:12px;color:var(--muted)}.gh-pagination[hidden]{display:none}.gh-card{min-width:0;background:linear-gradient(145deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:14px;padding:14px;display:flex;flex-direction:column;gap:8px}.gh-card-head{display:flex;align-items:center;justify-content:space-between;gap:8px}.gh-card h3{font-size:15px;margin:0;overflow-wrap:anywhere}.gh-owner{font-size:10px;color:var(--muted);direction:ltr;text-align:left;overflow-wrap:anywhere}.gh-desc{font-size:12px;color:var(--muted);margin:0;line-height:1.8}.gh-tags{display:flex;flex-wrap:wrap;gap:5px}.gh-tag{font-size:10px;color:var(--link);background:#123047;border:1px solid var(--line);border-radius:20px;padding:2px 8px}.gh-meta{display:flex;flex-wrap:wrap;gap:7px 13px;color:var(--muted);font-size:10px}.gh-quality{font-size:10px;font-weight:700;color:#a5e5ff}.gh-release{font-size:11px;color:var(--text);background:#102f36;border:1px solid #17605c;border-radius:9px;padding:7px 9px;line-height:1.7}.gh-release strong{color:#8ee6c7}.gh-new-badge{display:inline-block;font-size:10px;font-weight:800;color:#fff;background:#9a3412;border-radius:20px;padding:3px 8px;margin-inline-start:5px}.gh-prev-badge{display:inline-block;font-size:10px;color:#b9d8ff;background:#17314c;border:1px solid #315778;border-radius:20px;padding:3px 8px}.gh-actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:auto;padding-top:4px}.gh-actions a{font-size:11px;font-weight:700;border:1px solid var(--line);background:var(--panel);border-radius:8px;padding:5px 10px}
@media(max-width:720px){main{width:calc(100% - 18px);margin:10px auto 25px}header{padding:14px}.section{padding:12px}.gh-controls{grid-template-columns:1fr 1fr}.gh-search-field{grid-column:1/-1}.gh-grid{grid-template-columns:1fr}}
""" 
    github_page_doc = """<!doctype html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#101827"><title>برنامه‌های جدید GitHub | همیار VPN Proxy</title><style>__GH_CSS__</style></head><body><main>
<header><div class="brand"><div class="logo">H</div><div><h1>همیار وی‌پی‌ان پروکسی</h1><p class="subtitle">مرکز معرفی و بررسی برنامه‌های VPN و پروکسی در GitHub</p></div></div><a href="../" aria-label="بازگشت به صفحه اصلی">بازگشت به همیار ←</a></header>
<nav class="main-nav" aria-label="مسیر صفحه"><a href="./">برنامه‌های GitHub</a><a href="../#subscriptions">اشتراک‌ها</a><a href="../#tools">ابزارها</a><a href="../">صفحه اصلی</a></nav>
__GH_SECTION__
</main><script>__GH_SCRIPT__</script></body></html>"""
    github_page_doc = github_page_doc.replace("__GH_CSS__", github_styles).replace("__GH_SECTION__", github_projects_section).replace("__GH_SCRIPT__", github_script)
    github_page_dir = PUBLIC / "github-updates"
    github_page_dir.mkdir(parents=True, exist_ok=True)
    (github_page_dir / "index.html").write_text(github_page_doc, encoding="utf-8")

    html_doc = f"""<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#101827">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Vazirmatn:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<meta name="description" content="اشتراک‌های عمومی VPN، آمار جمع‌آوری، تست اتصال و سرعت واقعی HamyarVPNProxy">
<title>همیار وی‌پی‌ان پروکسی | داشبورد</title>
<style>
:root{{--bg:#0b1220;--panel:#131e30;--panel2:#18263b;--muted:#9aabc2;--line:#26364d;--link:#7dd3fc;--text:#e7eef8;--accent:#38bdf8}}
*{{box-sizing:border-box}}
body{{margin:0;background:radial-gradient(ellipse at 85% -15%,#183653 0,transparent 42%),var(--bg);color:var(--text);font:15px/1.85 "Vazirmatn",Tahoma,Arial,sans-serif;letter-spacing:-.12px}}
a{{color:var(--link);text-decoration:none}}a:hover{{color:#bae6fd}}
main{{width:min(100% - 28px,1120px);margin:28px auto 50px}}
header{{position:relative;overflow:hidden;display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap;padding:26px 28px;background:linear-gradient(115deg,#102b43 0%,#14263e 52%,#172039 100%);border:1px solid #2b4562;border-radius:24px;box-shadow:0 18px 48px #02081755}}header:after{{content:"";position:absolute;width:250px;height:250px;border-radius:50%;left:-85px;top:-145px;background:#38bdf822;filter:blur(4px);pointer-events:none}}header>*{{position:relative;z-index:1}}
.brand{{display:flex;align-items:center;gap:13px}}.logo{{width:54px;height:54px;display:grid;place-items:center;border-radius:18px;background:linear-gradient(145deg,#0891b2,#2563eb);color:#fff;font-size:25px;font-weight:900;box-shadow:0 8px 22px #0284c755}}
h1{{font-size:clamp(23px,4vw,32px);font-weight:900;margin:0;line-height:1.35;letter-spacing:-.6px}}.subtitle{{color:var(--muted);font-size:13px;margin:5px 0 0}}
.header-actions{{display:flex;align-items:center;gap:9px;flex-wrap:wrap}}.theme-select{{font:inherit;font-size:12px;color:var(--text);background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:7px 10px;cursor:pointer}}.theme-select:focus{{outline:2px solid var(--accent);outline-offset:2px}}.status{{border:1px solid #28546a;background:#103047;color:#a5e5ff;border-radius:30px;padding:5px 12px;font-size:12px;white-space:nowrap}}
.section{{margin-top:28px}}.section-head{{display:flex;align-items:end;justify-content:space-between;gap:10px;margin-bottom:10px}}
h2{{font-size:18px;margin:0}}.section-note{{font-size:12px;color:var(--muted)}}
.stats{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:13px;margin-top:18px}}
.stat{{position:relative;overflow:hidden;background:linear-gradient(145deg,var(--panel),var(--panel2));border:1px solid var(--line);border-radius:18px;padding:17px 18px;min-width:0;box-shadow:0 8px 22px #02081722}}.stat:after{{content:"";position:absolute;inset:auto -24px -45px auto;width:110px;height:110px;border-radius:50%;background:#38bdf810}}
.stat-label{{font-size:12px;color:var(--muted);display:block}}.stat-value{{font-size:clamp(22px,4vw,30px);font-weight:800;display:block;direction:ltr;text-align:right;line-height:1.4}}
.grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:11px}}
.client-grid{{display:grid;grid-template-columns:1fr;gap:14px}}
.client-panel{{background:linear-gradient(145deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:18px;padding:0;overflow:hidden;box-shadow:0 8px 24px #02081718}}
.client-summary{{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:16px 18px;cursor:pointer;list-style:none}}
.client-summary::-webkit-details-marker{{display:none}}
.client-summary:after{{content:"＋";display:grid;place-items:center;flex:0 0 30px;height:30px;border-radius:10px;background:#38bdf21a;color:var(--link);font-size:20px;font-weight:500}}
.client-panel[open] .client-summary:after{{content:"−"}}
.client-summary-copy{{display:grid;gap:3px;min-width:0}}
.client-summary-copy strong{{font-size:16px;color:var(--text)}}
.client-summary-copy small{{font-size:12px;color:var(--muted);font-weight:400}}
.fold-hint{{font-size:11px;color:var(--link);white-space:nowrap}}
.client-links{{padding:0 16px 16px;grid-template-columns:repeat(3,minmax(0,1fr))}}
.client-panel .grid{{grid-template-columns:repeat(3,minmax(0,1fr))}}
.link-card{{position:relative;display:flex;flex-direction:column;gap:3px;min-width:0;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:13px 14px;transition:transform .18s,border-color .18s,background .18s,box-shadow .18s}}
.link-card:hover{{background:var(--panel2);border-color:#39728c;text-decoration:none;transform:translateY(-2px);box-shadow:0 8px 18px #02081724}}.link-share-wrap{{position:relative;min-width:0}}.link-share-wrap>.link-card{{height:100%;padding-left:54px}}.qr-share{{position:absolute;left:8px;top:8px;border:1px solid var(--line);background:var(--panel2);color:var(--link);border-radius:8px;padding:4px 7px;font:700 11px Vazirmatn,Tahoma;cursor:pointer}}.qr-modal{{position:fixed;inset:0;z-index:1000;background:#020817cc;display:none;align-items:center;justify-content:center;padding:16px}}.qr-modal.open{{display:flex}}.qr-box{{width:min(100%,440px);max-height:90vh;overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:18px}}.qr-code{{display:grid;place-items:center;min-height:220px;background:#fff;border-radius:12px;padding:12px;margin:12px auto;max-width:260px}}.qr-actions{{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}}.qr-actions button,.qr-actions label{{border:1px solid var(--line);background:var(--panel2);color:var(--text);border-radius:9px;padding:8px 11px;font:inherit;font-size:12px;cursor:pointer}}.qr-value{{width:100%;min-height:68px;direction:ltr;text-align:left;overflow-wrap:anywhere;background:var(--panel2);border:1px solid var(--line);border-radius:9px;padding:9px;color:var(--text)}}
.link-card>span:first-child{{font-weight:700;color:var(--text);padding-left:45px}}
.link-card small{{font-size:11px;color:var(--muted)}}.count{{position:absolute;left:12px;top:11px;font-size:12px;color:#a5e5ff;background:#12354a;padding:1px 8px;border-radius:20px;direction:ltr}}
.country-panel{{background:linear-gradient(145deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:16px;padding:16px}}.country-panel label{{display:block;font-size:12px;color:var(--muted);margin-bottom:7px}}.country-controls{{display:flex;gap:10px;flex-wrap:wrap}}.country-controls select{{flex:1;min-width:190px;font:inherit;color:var(--text);background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px}}.country-download{{display:inline-flex;align-items:center;justify-content:center;background:#075985;color:#fff;border-radius:10px;padding:9px 14px;font-weight:700;font-size:13px}}.country-download[aria-disabled="true"]{{opacity:.45;pointer-events:none}}
.table-wrap{{overflow-x:auto;border:1px solid var(--line);border-radius:13px;background:var(--panel)}}
table{{width:100%;border-collapse:collapse;min-width:500px}}th,td{{padding:10px 13px;text-align:right;border-bottom:1px solid var(--line)}}th{{font-size:12px;color:var(--muted);background:#172438}}td{{font-size:13px}}tr:last-child td{{border-bottom:0}}
.chips{{display:flex;flex-wrap:wrap;gap:7px}}.chip{{background:#172438;border:1px solid var(--line);color:#bac9dc;border-radius:30px;padding:3px 10px;font-size:11px}}
footer{{margin-top:30px;padding:20px;background:var(--panel);border:1px solid var(--line);border-radius:18px;color:var(--muted);font-size:12px}}
.times{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:12px}}.time{{background:#111c2d;border:1px solid var(--line);padding:10px 12px;border-radius:10px;overflow-wrap:anywhere}}.time b{{display:block;color:#c5d5e8;font-size:12px}}.time span{{font-size:11px;color:var(--muted);direction:ltr;display:block;text-align:right}}
.app-groups{{display:grid;grid-template-columns:1fr;gap:14px}}.app-group{{background:var(--panel2);border:1px solid var(--line);border-radius:16px;padding:15px}}.app-group h3{{margin:0 0 4px;font-size:16px}}.app-note{{color:var(--muted);font-size:12px;margin:0 0 12px}}.app-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}.app-card{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:12px;min-width:0}}.app-card-heading{{display:flex;align-items:center;gap:10px;min-height:44px}}.app-icon{{width:42px;height:42px;flex:0 0 42px;object-fit:contain;border-radius:11px;background:var(--panel2);border:1px solid var(--line);padding:3px}}.app-card b{{display:block;color:var(--text);font-size:14px}}.app-card p{{margin:4px 0 10px;color:var(--muted);font-size:12px;line-height:1.7}}.app-actions{{display:flex;flex-wrap:wrap;gap:8px}}.app-actions a{{display:inline-block;border:1px solid var(--line);border-radius:8px;padding:4px 9px;font-size:11px;background:var(--panel2)}}@media(max-width:520px){{.app-grid{{grid-template-columns:1fr}}}}

.gh-controls{{display:grid;grid-template-columns:1.2fr 2fr 1.2fr auto;gap:9px;align-items:end;background:var(--panel2);border:1px solid var(--line);border-radius:14px;padding:12px;margin:12px 0}}
.gh-field{{display:grid;gap:5px;color:var(--muted);font-size:11px;min-width:0}}
.gh-field select,.gh-field input{{width:100%;min-width:0;font:inherit;font-size:12px;color:var(--text);background:var(--panel);border:1px solid var(--line);border-radius:9px;padding:9px 10px}}
.gh-refresh{{font:inherit;font-size:12px;font-weight:700;color:#fff;background:#075985;border:1px solid #0e7490;border-radius:9px;padding:9px 13px;cursor:pointer;white-space:nowrap}}
.gh-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px}}
.gh-card{{min-width:0;background:linear-gradient(145deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:14px;padding:14px;display:flex;flex-direction:column;gap:8px}}
.gh-card-head{{display:flex;align-items:center;justify-content:space-between;gap:8px}}
.gh-card h3{{font-size:15px;margin:0;overflow-wrap:anywhere}}
.gh-owner{{font-size:10px;color:var(--muted);direction:ltr;text-align:left;overflow-wrap:anywhere}}
.gh-desc{{font-size:12px;color:var(--muted);margin:0;line-height:1.8}}
.gh-tags{{display:flex;flex-wrap:wrap;gap:5px}}
.gh-tag{{font-size:10px;color:var(--link);background:#123047;border:1px solid var(--line);border-radius:20px;padding:2px 8px}}
.gh-meta{{display:flex;flex-wrap:wrap;gap:7px 13px;color:var(--muted);font-size:10px}}
.gh-quality{{font-size:10px;font-weight:700;color:#a5e5ff}}
.gh-release{{font-size:11px;color:var(--text);background:#102f36;border:1px solid #17605c;border-radius:9px;padding:7px 9px;line-height:1.7}}
.gh-release strong{{color:#8ee6c7}}
.gh-new-badge{{display:inline-block;font-size:10px;font-weight:800;color:#fff;background:#9a3412;border-radius:20px;padding:3px 8px;margin-inline-start:5px}}
.gh-prev-badge{{display:inline-block;font-size:10px;color:#b9d8ff;background:#17314c;border:1px solid #315778;border-radius:20px;padding:3px 8px}}
.gh-actions{{display:flex;flex-wrap:wrap;gap:8px;margin-top:auto;padding-top:4px}}
.gh-actions a{{font-size:11px;font-weight:700;border:1px solid var(--line);background:var(--panel);border-radius:8px;padding:5px 10px}}
@media(max-width:720px){{.gh-controls{{grid-template-columns:1fr 1fr}}.gh-search-field{{grid-column:1/-1}}.gh-grid{{grid-template-columns:1fr}}}}

.main-nav{{position:sticky;top:8px;z-index:50;display:flex;gap:7px;overflow-x:auto;scrollbar-width:none;margin:14px 0 4px;padding:8px;background:#101d30dd;backdrop-filter:blur(16px);border:1px solid var(--line);border-radius:15px;box-shadow:0 8px 24px #02081733}}
.main-nav::-webkit-scrollbar{{display:none}}
.main-nav a{{flex:1 0 auto;text-align:center;padding:8px 16px;border-radius:10px;color:var(--muted);font-size:13px;font-weight:700;transition:background .18s,color .18s}}
.main-nav a:hover,.main-nav a.active{{background:linear-gradient(120deg,#0e7490,#1d4ed8);color:#fff}}
.page-section{{scroll-margin-top:86px;margin-top:22px;padding:18px;background:linear-gradient(145deg,#122137aa,#0e1929aa);border:1px solid #263a52;border-radius:22px;box-shadow:0 12px 30px #02081720}}
.page-section>.section:first-child{{margin-top:8px}}
.page-section>.section{{margin-top:22px}}
.page-section>.section:first-of-type{{margin-top:8px}}
.page-section>.section-head{{margin-bottom:14px}}
#home .stats{{margin-top:8px}}
@media(max-width:720px){{.main-nav{{top:5px;margin:9px 0 2px;padding:6px;gap:4px}}.main-nav a{{padding:8px 13px;font-size:12px}}.page-section{{padding:12px;border-radius:17px;margin-top:14px;scroll-margin-top:68px}}}}
@media(prefers-color-scheme:light){{html[data-theme="system"] .main-nav{{background:#ffffffdd}}html[data-theme="system"] .page-section{{background:linear-gradient(145deg,#ffffff,#f5f8fc);border-color:var(--line)}}}}
html[data-theme="light"] .main-nav{{background:#ffffffdd}}
html[data-theme="light"] .page-section{{background:linear-gradient(145deg,#ffffff,#f5f8fc);border-color:var(--line)}}

html[data-theme="dark"]{{color-scheme:dark}}
html[data-theme="light"] .main-nav{{background:#ffffffdd;color:#172235;border-color:#d6deea}}
html[data-theme="light"] .main-nav a{{color:#075985}}
html[data-theme="light"] .section,html[data-theme="light"] .page-section{{background:linear-gradient(145deg,#fff,#f5f8fc);border-color:#d6deea;color:#172235}}
html[data-theme="light"] .time,html[data-theme="light"] .stat,html[data-theme="light"] .link-card,html[data-theme="light"] .client-summary,html[data-theme="light"] .client-links{{background:#fff;color:#172235;border-color:#d6deea}}
html[data-theme="light"] .chip,html[data-theme="light"] .theme-select,html[data-theme="light"] input,html[data-theme="light"] select{{background:#f4f7fb;color:#172235;border-color:#d6deea}}
html[data-theme="light"] .qr-box{{background:#fff;color:#172235}}
html[data-theme="light"] .qr-value{{background:#f4f7fb;color:#172235;border-color:#d6deea}}

html[data-theme="light"]{{color-scheme:light;--bg:#f3f6fb;--panel:#ffffff;--panel2:#eaf0f8;--muted:#58677c;--line:#d6deea;--link:#075985;--text:#172235;--accent:#0284c7}}
html[data-theme="light"] body{{background:radial-gradient(ellipse at 85% -15%,#dcecf8 0,transparent 42%),var(--bg)}}
html[data-theme="light"] header{{background:linear-gradient(120deg,#ffffff,#edf3fa)}}
html[data-theme="light"] .logo{{background:#0e7490;color:#e0f2fe}}
html[data-theme="light"] .status{{border-color:#a8d7e8;background:#e1f4fb;color:#07536c}}
html[data-theme="light"] .count{{color:#07536c;background:#e1f4fb}}
html[data-theme="light"] th{{background:#edf2f8}}
html[data-theme="light"] .chip{{background:#f4f7fb;color:#43536a}}
html[data-theme="light"] .time{{background:#f8fafd}}
html[data-theme="light"] .time b{{color:#33445c}}
html[data-theme="light"] a:hover{{color:#0369a1}}
html[data-theme="light"] .link-card:hover{{background:#f1f6fc;border-color:#8bbbd0}}
html[data-theme="light"] .theme-select{{background:#fff}}.theme-toggle{{border:1px solid var(--line);background:var(--panel);color:var(--text);border-radius:10px;padding:8px 11px;cursor:pointer;font-size:16px}}.history-chart{{display:flex;align-items:end;gap:5px;min-height:150px;padding:12px 4px 25px;border-bottom:1px solid var(--line);overflow-x:auto}}.history-bar{{flex:1 0 10px;min-width:10px;background:linear-gradient(180deg,#38bdf8,#0e7490);border-radius:5px 5px 0 0;position:relative}}.history-bar span{{position:absolute;bottom:-22px;left:50%;transform:translateX(-50%);font-size:9px;color:var(--muted);white-space:nowrap}}
@media(prefers-color-scheme:light){{html[data-theme="system"]{{color-scheme:light;--bg:#f3f6fb;--panel:#fff;--panel2:#eaf0f8;--muted:#58677c;--line:#d6deea;--link:#075985;--text:#172235;--accent:#0284c7}}html[data-theme="system"] body{{background:radial-gradient(ellipse at 85% -15%,#dcecf8 0,transparent 42%),var(--bg)}}html[data-theme="system"] header{{background:linear-gradient(120deg,#fff,#edf3fa)}}html[data-theme="system"] .status{{border-color:#a8d7e8;background:#e1f4fb;color:#07536c}}html[data-theme="system"] .count{{color:#07536c;background:#e1f4fb}}html[data-theme="system"] th{{background:#edf2f8}}html[data-theme="system"] .chip{{background:#f4f7fb;color:#43536a}}html[data-theme="system"] .time{{background:#f8fafd}}html[data-theme="system"] .time b{{color:#33445c}}}}
@media(max-width:720px){{main{{width:min(100% - 20px,1120px);margin:12px auto 30px}}header{{padding:18px;border-radius:19px}}.stats{{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}}.grid,.client-panel .grid{{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}}.client-links{{padding:0 10px 12px}}.client-summary{{padding:14px}}.stat{{padding:11px}}.times{{grid-template-columns:1fr}}}}
@media(max-width:390px){{.grid{{grid-template-columns:1fr}}.status{{display:none}}.fold-hint{{display:none}}.client-summary-copy small{{font-size:11px}}}}
</style>
</head>
<body>
<main>
<header>
 <div class="brand"><div class="logo">H</div><div><h1>همیار وی‌پی‌ان پروکسی</h1><p class="subtitle">اشتراک‌های عمومی، آمار جمع‌آوری و سنجش کیفیت کانفیگ‌ها</p></div></div>
 <div class="header-actions"><a href="sources-manager/" class="status" style="text-decoration:none">⚙ مدیریت منابع</a><button type="button" id="qr-scan-open" class="qr-share" style="position:static">اسکن QR</button><label class="section-note" for="theme-choice">قالب</label><select id="theme-choice" class="theme-select" aria-label="انتخاب قالب"><option value="dark">تاریک</option><option value="light">روشن</option><option value="system">مطابق دستگاه</option></select><button type="button" id="theme-toggle" class="theme-toggle" aria-label="تغییر سریع تم" title="تغییر سریع تم">☀️</button><span class="status">● داشبورد آمار واقعی</span></div>
</header>

<nav class="main-nav" aria-label="بخش‌های سایت">
 <a href="#home">خانه</a><a href="#subscriptions">اشتراک‌ها</a><a href="#countries">کشورها</a><a href="#tools">ابزارها</a><a href="github-updates/">Check VPN GitHub</a>
</nav>

<div class="page-section" id="home">
 <div class="section-head"><h2>نمای کلی همیار</h2><span class="section-note">وضعیت و آمار آخرین گزارش‌ها</span></div>
<section class="stats" aria-label="آمار کلی">
 <div class="stat"><span class="stat-label">کانفیگ‌های جمع‌آوری‌شده</span><span class="stat-value">{total:,}</span></div>
 <div class="stat"><span class="stat-label">اتصال موفق</span><span class="stat-value">{conn_total:,}</span></div>
 <div class="stat"><span class="stat-label">تست سرعت موفق</span><span class="stat-value">{speed_total:,}</span></div>
 <div class="stat"><span class="stat-label">سرعت بالاتر از ۵ Mbps</span><span class="stat-value">{fast_total:,}</span></div>
</section>

</div>

<div class="page-section" id="subscriptions">
<section class="section">
 <div class="section-head"><h2>لینک‌های جداگانه کلاینت‌ها</h2><span class="section-note">هر کلاینت در بخش مستقل؛ ساب‌های اصلی بدون فیلتر تست</span></div>
 {client_sections}
</section>

<section class="section">
 <div class="section-head"><h2>ساب ترکیبی عمومی چندپروتکلی</h2><span class="section-note">شامل پروتکل‌های متنوع؛ سازگاری به پشتیبانی کلاینت بستگی دارد</span></div>
 <div class="grid">{generic_links}</div>
</section>

<section class="section">
 <details class="client-panel vpn-gate-panel">
  <summary class="client-summary">
   <span class="client-summary-copy">
    <strong>VPN Gate · پروفایل‌های OpenVPN</strong>
    <small>فایل‌های مستقل؛ ساب خودکار نیستند و باید در OpenVPN وارد شوند</small>
   </span><span class="fold-hint">نمایش پروفایل‌ها</span>
  </summary>
  <div class="grid client-links">{vpn_gate_links}</div>
 </details>
</section>

</div>

<div class="page-section" id="countries">
<section class="section" id="country-search">
 <div class="section-head"><h2>جستجوی کانفیگ بر اساس کشور</h2><span class="section-note">بر اساس پرچم کشور درج‌شده در نام کانفیگ‌ها</span></div>
 <div class="country-panel">
  <label for="country-choice">کشور سرور</label>
  <div class="country-controls">
   <select id="country-choice" aria-label="انتخاب کشور"><option value="">در حال دریافت کانفیگ‌ها…</option></select>
   <a id="country-download" class="country-download" href="#" aria-disabled="true" download="hamyar-country-configs.txt">دریافت کانفیگ‌های این کشور</a>
  </div>
  <p id="country-result" class="section-note" aria-live="polite">در حال بررسی کشور کانفیگ‌ها…</p>
 </div>
</section>

</div>

<div class="page-section" id="tools">
<section class="section">
 <div class="section-head"><h2>خروجی‌های تست</h2><span class="section-note">نتایج مستقل از ساب اصلی</span></div>
 <div class="grid">{test_links}</div>
</section>

<section class="section">
 <div class="section-head"><h2>آمار تفکیکی پروتکل‌ها</h2><span class="section-note">برای دریافت، روی نام پروتکل بزنید</span></div>
 <label class="section-note" for="protocol-filter">نمایش: </label><select id="protocol-filter" class="theme-select"><option value="all">همه پروتکل‌ها</option><option value="vless">VLESS</option><option value="vmess">VMess</option><option value="trojan">Trojan</option><option value="ss">Shadowsocks</option><option value="ssr">ShadowsocksR</option><option value="hysteria">Hysteria</option><option value="hysteria2">Hysteria 2</option><option value="tuic">TUIC</option><option value="wireguard">WireGuard</option><option value="socks">SOCKS</option></select>
 <div class="table-wrap"><table id="protocol-table">
 <thead><tr><th>پروتکل</th><th>جمع‌آوری</th><th>اتصال موفق</th><th>سرعت‌سنجی موفق</th></tr></thead>
 <tbody>{protocol_rows}</tbody>
 </table></div>
</section>

<section class="section" id="speed-history-panel">
 <div class="section-head"><h2>روند کیفیت در تست‌های اخیر</h2><span class="section-note">بر اساس تعداد تست سرعت موفق</span></div>
 <p id="history-summary" class="section-note">در حال بارگذاری تاریخچه…</p><div id="history-chart" class="history-chart" role="img" aria-label="روند تعداد تست‌های سرعت موفق"></div><a href="speed-history.json" target="_blank" rel="noopener">دریافت داده خام تاریخچه</a>
</section>

<section class="section">
 <div class="section-head"><h2>برترین کانفیگ‌ها بر اساس پروتکل</h2><span class="section-note">رتبه‌بندی با سرعت دانلود واقعی</span></div>
 <div class="grid">{protocol_speed_links or '<p class="section-note">هنوز نتیجه تست سرعتی ثبت نشده است.</p>'}</div>
</section>

<section class="section">
 <div class="section-head"><h2>منابع دریافت</h2><span class="section-note">{len(sources)} منبع پیکربندی‌شده</span></div>
 <div class="chips">{source_chips}</div>
</section>

<section class="section" id="latest-app-releases">
 <div class="section-head"><h2>آخرین نسخه برنامه‌های VPN</h2><span class="section-note">انتشارهای پایدار پروژه‌های رصدشده در GitHub</span></div>
 <div id="app-release-list" class="app-grid"><p class="section-note">در حال دریافت نسخه‌ها…</p></div>
</section>

<section class="section" id="recommended-apps">
 <div class="section-head"><h2>برنامه‌های پیشنهادی برای استفاده از ساب</h2><span class="section-note">مخزن رسمی و لینک دریافت</span></div>
 <p class="section-note">برای استفاده از اشتراک‌ها یکی از کلاینت‌های زیر را نصب کنید. نوع لینک را مطابق کلاینت انتخاب کنید: ساب Xray برای v2rayN و v2rayNG، فایل Clash برای کلاینت‌های Mihomo و فایل JSON برای Sing-box. همه لینک‌ها به مخزن رسمی پروژه و صفحه انتشار آن هدایت می‌شوند.</p>
 {app_sections}
</section>

</div>

<footer>
 <div>زمان به‌روزرسانی گزارش‌ها</div>
 <div class="times">
  <div class="time"><b>آخرین جمع‌آوری</b><span>{updated}</span></div>
  <div class="time"><b>آخرین تست اتصال</b><span>{conn_time}</span></div>
  <div class="time"><b>آخرین تست سرعت</b><span>{speed_time}</span></div>
 </div>
 <p>سرعت‌ها روی سرور GitHub Actions اندازه‌گیری می‌شوند و لزوماً سرعت اینترنت اپراتور یا دستگاه شما را نشان نمی‌دهند. تست سرعت از داخل تونل هر کانفیگ انجام می‌شود.</p>
</footer>
<div class="qr-modal" id="qr-modal"><div class="qr-box"><h3 id="qr-title">اشتراک‌گذاری با QR</h3><div id="qr-code" class="qr-code"></div><textarea id="qr-value" class="qr-value" readonly></textarea><div class="qr-actions"><button id="qr-copy" type="button">کپی متن</button><button id="qr-share" type="button">اشتراک‌گذاری</button><button id="qr-save" type="button">ذخیره QR</button><button id="qr-scan" type="button">اسکن دوربین</button><label>خواندن تصویر<input id="qr-image" type="file" accept="image/*" hidden></label><button id="qr-close" type="button">بستن</button></div><video id="qr-video" playsinline style="display:none;width:100%"></video><p id="qr-status" class="section-note"></p><textarea id="qr-result" class="qr-value" readonly></textarea></div></div>
</main>
<script src="./qrcode.min.js"></script>
<script>
(function(){{
  const links = Array.from(document.querySelectorAll(".main-nav a"));
  const sections = links.filter(a => a.getAttribute("href").startsWith("#")).map(a => document.querySelector(a.getAttribute("href"))).filter(Boolean);
  if ("IntersectionObserver" in window) {{
    const observer = new IntersectionObserver(entries => {{
      entries.forEach(entry => {{
        if (!entry.isIntersecting) return;
        links.forEach(a => a.classList.toggle("active", a.getAttribute("href") === "#" + entry.target.id));
      }});
    }}, {{rootMargin:"-25% 0px -60% 0px",threshold:0}});
    sections.forEach(section => observer.observe(section));
  }}
  links.forEach(a => a.addEventListener("click", () => {{
    links.forEach(item => item.classList.toggle("active", item === a));
  }}));
  if (links[0]) links[0].classList.add("active");
}})();
(function(){{
  const select = document.getElementById("country-choice");
  const download = document.getElementById("country-download");
  const result = document.getElementById("country-result");
  const names = {{US:"آمریکا",GB:"بریتانیا",DE:"آلمان",NL:"هلند",FR:"فرانسه",CA:"کانادا",SG:"سنگاپور",JP:"ژاپن",KR:"کره جنوبی",HK:"هنگ‌کنگ",TW:"تایوان",TR:"ترکیه",IR:"ایران",RU:"روسیه",FI:"فنلاند",SE:"سوئد",NO:"نروژ",CH:"سوئیس",IT:"ایتالیا",ES:"اسپانیا",PL:"لهستان",RO:"رومانی",CZ:"جمهوری چک",AT:"اتریش",BE:"بلژیک",UA:"اوکراین",IN:"هند",BR:"برزیل",AU:"استرالیا",AE:"امارات",ID:"اندونزی",TH:"تایلند",VN:"ویتنام",MY:"مالزی",PH:"فیلیپین",KZ:"قزاقستان",GE:"گرجستان",AM:"ارمنستان",AZ:"آذربایجان",IL:"اسرائیل",SA:"عربستان",MX:"مکزیک",AR:"آرژانتین",ZA:"آفریقای جنوبی",IS:"ایسلند",LU:"لوکزامبورگ",GR:"یونان",PT:"پرتغال",BG:"بلغارستان",HR:"کرواسی",RS:"صربستان",SK:"اسلواکی",DK:"دانمارک",IE:"ایرلند",NZ:"نیوزیلند"}};
  let groups = new Map();
  let objectUrl = null;
  fetch("all-plain.txt", {{cache:"no-store"}}).then(r => {{
    if (!r.ok) throw new Error("subscription unavailable");
    return r.text();
  }}).then(raw => {{
    const lines = raw.split(/\\r?\\n/).filter(line => line.trim());
    const flagPattern = /[\\u{{1F1E6}}-\\u{{1F1FF}}]{{2}}/u;
    lines.forEach(line => {{
      let remark = line;
      const hashAt = line.indexOf("#");
      if (hashAt >= 0) {{
        try {{ remark = decodeURIComponent(line.slice(hashAt + 1)); }} catch (_) {{}}
      }}
      const match = remark.match(flagPattern);
      if (!match) return;
      const code = Array.from(match[0]).map(ch => String.fromCharCode(ch.codePointAt(0)-0x1F1E6+65)).join("");
      if (!/^[A-Z]{{2}}$/.test(code)) return;
      if (!groups.has(code)) groups.set(code, []);
      groups.get(code).push(line);
    }});
    select.innerHTML = '<option value="">انتخاب کشور…</option>';
    Array.from(groups.keys()).sort((a,b) => groups.get(b).length-groups.get(a).length || a.localeCompare(b)).forEach(code => {{
      const option = document.createElement("option");
      option.value = code;
      option.textContent = code + " · " + (names[code] || code) + " · " + groups.get(code).length.toLocaleString("fa-IR") + " کانفیگ";
      select.appendChild(option);
    }});
    const total = Array.from(groups.values()).reduce((sum, items) => sum + items.length, 0);
    result.textContent = groups.size.toLocaleString("fa-IR") + " کشور شناسایی شد · " + total.toLocaleString("fa-IR") + " کانفیگ دارای کشور";
  }}).catch(() => {{
    select.innerHTML = '<option value="">فهرست کانفیگ‌ها در دسترس نیست</option>';
    result.textContent = "بارگذاری ساب ناموفق بود؛ پس از بروزرسانی صفحه دوباره تلاش کنید.";
  }});
  select.addEventListener("change", function() {{
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = null;
    if (!this.value || !groups.has(this.value)) {{
      download.href = "#";
      download.setAttribute("aria-disabled", "true");
      result.textContent = "برای فیلتر کانفیگ‌ها یک کشور انتخاب کنید.";
      return;
    }}
    const items = groups.get(this.value);
    const blob = new Blob([items.join("\\n") + "\\n"], {{type:"text/plain;charset=utf-8"}});
    objectUrl = URL.createObjectURL(blob);
    download.href = objectUrl;
    download.download = "hamyar-" + this.value.toLowerCase() + "-configs.txt";
    download.setAttribute("aria-disabled", "false");
    result.textContent = items.length.toLocaleString("fa-IR") + " کانفیگ از " + (names[this.value] || this.value) + " آماده دریافت است.";
  }});
}})();

(function(){{ 
  const filter = document.getElementById("protocol-filter");
  const table = document.getElementById("protocol-table");
  if (filter && table) filter.addEventListener("change", function() {{
    Array.from(table.querySelectorAll("tbody tr")).forEach(row => {{
      const label = row.cells[0].textContent.trim().toLowerCase();
      const selected = Array.from(filter.options).find(option => option.textContent.trim().toLowerCase() === label);
      row.hidden = filter.value !== "all" && (!selected || selected.value !== filter.value);
    }});
  }});
}})();
(function(){{ 
  const chart = document.getElementById("history-chart"), summary = document.getElementById("history-summary");
  fetch("speed-history.json", {{cache:"no-store"}}).then(r => {{if (!r.ok) throw Error(); return r.json();}}).then(data => {{
    const rows = (data.snapshots || []).slice(-56);
    if (!rows.length) throw Error();
    const max = Math.max(1, ...rows.map(x => Number(x.passed_count || 0)));
    chart.innerHTML = rows.map(x => {{
      const count = Number(x.passed_count || 0), height = Math.max(5, count / max * 125);
      return '<div class="history-bar" style="height:'+height+'px" title="'+String(x.tested_at || "").slice(0,16)+' · '+count+' موفق"><span>'+String(x.tested_at || "").slice(5,10)+'</span></div>';
    }}).join("");
    summary.textContent = rows.length+" نوبت ثبت شده · تعداد تست‌های موفق از "+Number(rows[0].passed_count || 0)+" به "+Number(rows[rows.length-1].passed_count || 0)+" رسیده است.";
  }}).catch(() => {{summary.textContent="تاریخچه هنوز داده‌ای ندارد یا فایل آن در دسترس نیست."; }});
}})();
(function(){{ 
  const target = document.getElementById("app-release-list");
  fetch("github-projects.json", {{cache:"no-store"}}).then(r => {{if (!r.ok) throw Error(); return r.json();}}).then(data => {{
    const rows = (data.projects || []).filter(p => p.latest_version && p.latest_release_url).sort((a,b) => String(b.latest_release_published_at).localeCompare(String(a.latest_release_published_at))).slice(0,12);
    if (!rows.length) throw Error();
    target.innerHTML = rows.map(p => '<article class="app-card"><div class="app-card-heading"><b>'+String(p.name || p.full_name).replace(/[&<>"]/g,"")+'</b></div><p>نسخه پایدار: <strong>'+String(p.latest_version).replace(/[&<>"]/g,"")+'</strong></p><p class="app-note">'+(p.latest_release_published_at ? new Date(p.latest_release_published_at).toLocaleDateString("fa-IR") : "تاریخ نامشخص")+'</p><div class="app-actions"><a href="'+p.latest_release_url+'" target="_blank" rel="noopener">دریافت نسخه</a><a href="'+p.url+'" target="_blank" rel="noopener">مخزن پروژه</a></div></article>').join("");
  }}).catch(() => {{target.innerHTML='<p class="section-note">اطلاعات انتشارها فعلاً در دسترس نیست.</p>'; }});
}})();

(function(){{
  const root = document.documentElement;
  const selector = document.getElementById("theme-choice");
  const toggle = document.getElementById("theme-toggle");
  const key = "hamyar-dashboard-theme-v4";
  const media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  const valid = ["dark", "light", "system"];
  let mode = "system";

  function resolve(value) {{
    return value === "system" ? (media && media.matches ? "dark" : "light") : value;
  }}
  function apply(value, persist = true) {{
    mode = valid.includes(value) ? value : "system";
    const resolved = resolve(mode);
    root.setAttribute("data-theme-mode", mode);
    root.setAttribute("data-theme", resolved);
    root.style.colorScheme = resolved;
    if (selector) selector.value = mode;
    if (toggle) {{
      toggle.textContent = resolved === "light" ? "🌙" : "☀️";
      toggle.title = resolved === "light" ? "فعال‌کردن تم تاریک" : "فعال‌کردن تم روشن";
      toggle.setAttribute("aria-pressed", resolved === "dark" ? "true" : "false");
    }}
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", resolved === "light" ? "#f3f6fb" : "#101827");
    if (persist) {{
      try {{ localStorage.setItem(key, mode); }} catch (_) {{}}
    }}
  }}

  try {{
    const saved = localStorage.getItem(key) || localStorage.getItem("hamyar-dashboard-theme-v3") ||
      localStorage.getItem("hamyar-dashboard-theme-v2");
    if (saved && valid.includes(saved)) mode = saved;
  }} catch (_) {{}}
  apply(mode, false);

  if (selector) selector.addEventListener("change", () => apply(selector.value));
  if (toggle) toggle.addEventListener("click", () => {{
    const current = root.getAttribute("data-theme");
    apply(current === "light" ? "dark" : "light");
  }});
  if (media) {{
    const onSystemChange = () => {{ if (mode === "system") apply("system", false); }};
    if (media.addEventListener) media.addEventListener("change", onSystemChange);
    else if (media.addListener) media.addListener(onSystemChange);
  }}
}})();
(function(){{
  const modal = document.getElementById("qr-modal");
  const box = document.getElementById("qr-code");
  const value = document.getElementById("qr-value");
  const title = document.getElementById("qr-title");
  const status = document.getElementById("qr-status");
  const video = document.getElementById("qr-video");
  const result = document.getElementById("qr-result");
  const imageInput = document.getElementById("qr-image");
  let stream = null;
  let scanFrame = 0;

  if (!modal || !box || !value || !status) return;
  const message = (text) => {{ status.textContent = text || ""; }};

  function stopCamera() {{
    if (scanFrame) cancelAnimationFrame(scanFrame);
    scanFrame = 0;
    if (stream) {{
      stream.getTracks().forEach(track => track.stop());
      stream = null;
    }}
    if (video) {{
      video.pause();
      video.srcObject = null;
      video.style.display = "none";
    }}
  }}
  function closeModal() {{
    stopCamera();
    modal.classList.remove("open");
  }}
  function showQr(text, label) {{
    const target = String(text || "").trim();
    if (!target) {{ message("این لینک خالی است."); return; }}
    value.value = target;
    if (title) title.textContent = label || "اشتراک‌گذاری با QR";
    box.replaceChildren();
    if (result) result.value = "";
    message("");
    modal.classList.add("open");

    try {{
      if (typeof window.QRCode !== "function") {{
        throw new Error("کتابخانه QR بارگذاری نشده است");
      }}
      new window.QRCode(box, {{
        text: target,
        width: 240,
        height: 240,
        colorDark: "#000000",
        colorLight: "#ffffff",
        correctLevel: window.QRCode.CorrectLevel ? window.QRCode.CorrectLevel.M : 0
      }});
      if (!box.querySelector("canvas, img")) {{
        throw new Error("تصویر QR ساخته نشد");
      }}
      message("کد QR آماده است.");
    }} catch (error) {{
      box.replaceChildren();
      message("ساخت QR ناموفق بود. متن لینک را می‌توانید کپی کنید. " + (error && error.message ? error.message : ""));
    }}
  }}
  function scanned(text) {{
    if (result) result.value = text;
    message("QR با موفقیت خوانده شد.");
    stopCamera();
  }}

  document.addEventListener("click", (event) => {{
    const button = event.target.closest("[data-qr-href]");
    if (!button) return;
    event.preventDefault();
    try {{
      showQr(new URL(button.getAttribute("data-qr-href"), document.baseURI).href,
        button.getAttribute("data-qr-title"));
    }} catch (_) {{
      message("لینک این مورد معتبر نیست.");
    }}
  }});

  const scanOpen = document.getElementById("qr-scan-open");
  const close = document.getElementById("qr-close");
  const copy = document.getElementById("qr-copy");
  const share = document.getElementById("qr-share");
  const save = document.getElementById("qr-save");
  const scan = document.getElementById("qr-scan");

  if (scanOpen) scanOpen.addEventListener("click", () => showQr(location.href, "لینک سایت"));
  if (close) close.addEventListener("click", closeModal);
  modal.addEventListener("click", (event) => {{ if (event.target === modal) closeModal(); }});
  document.addEventListener("keydown", (event) => {{ if (event.key === "Escape") closeModal(); }});

  if (copy) copy.addEventListener("click", async () => {{
    try {{
      if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(value.value);
      else {{ value.focus(); value.select(); document.execCommand("copy"); }}
      message("لینک کپی شد.");
    }} catch (_) {{ message("کپی خودکار ممکن نیست؛ متن را انتخاب و کپی کنید."); }}
  }});
  if (share) share.addEventListener("click", async () => {{
    try {{
      if (navigator.share) await navigator.share({{title: "همیار VPN Proxy", text: value.value, url: value.value}});
      else if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(value.value);
      else {{ value.focus(); value.select(); document.execCommand("copy"); }}
    }} catch (error) {{ if (error && error.name !== "AbortError") message("اشتراک‌گذاری در این مرورگر پشتیبانی نشد."); }}
  }});
  if (save) save.addEventListener("click", () => {{
    const canvas = box.querySelector("canvas");
    const img = box.querySelector("img");
    let url = "";
    try {{
      if (canvas) url = canvas.toDataURL("image/png");
      else if (img && img.src) url = img.src;
      if (!url) throw new Error("QR آماده نیست");
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "hamyar-qr.png";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
    }} catch (_) {{ message("ابتدا باید کد QR ساخته شود."); }}
  }});

  if (scan) scan.addEventListener("click", async () => {{
    try {{
      if (!("BarcodeDetector" in window) || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia)
        throw new Error("اسکن QR در این مرورگر پشتیبانی نمی‌شود");
      stopCamera();
      stream = await navigator.mediaDevices.getUserMedia({{video: {{facingMode: {{ideal: "environment"}}}}}});
      video.srcObject = stream;
      video.style.display = "block";
      await video.play();
      const detector = new BarcodeDetector({{formats: ["qr_code"]}});
      const tick = async () => {{
        if (!stream) return;
        try {{
          const codes = await detector.detect(video);
          if (codes.length) {{ scanned(codes[0].rawValue); return; }}
        }} catch (_) {{}}
        scanFrame = requestAnimationFrame(tick);
      }};
      tick();
      message("دوربین فعال است؛ کد QR را مقابل دوربین بگیرید.");
    }} catch (error) {{
      stopCamera();
      message(error && error.message ? error.message : "دسترسی به دوربین ممکن نشد.");
    }}
  }});

  if (imageInput) imageInput.addEventListener("change", async (event) => {{
    const file = event.target.files && event.target.files[0];
    if (!file) return;
    try {{
      if (!("BarcodeDetector" in window)) throw new Error("خواندن QR از تصویر در این مرورگر پشتیبانی نمی‌شود");
      const bitmap = await createImageBitmap(file);
      const detector = new BarcodeDetector({{formats: ["qr_code"]}});
      const codes = await detector.detect(bitmap);
      if (codes.length) scanned(codes[0].rawValue);
      else message("در تصویر، کد QR پیدا نشد.");
      bitmap.close && bitmap.close();
    }} catch (error) {{
      message(error && error.message ? error.message : "خواندن تصویر ممکن نیست.");
    }} finally {{
      imageInput.value = "";
    }}
  }});
}})();
</script>
</body>
</html>"""
    (PUBLIC / "index.html").write_text(html_doc, encoding="utf-8")


if __name__ == "__main__":
    main()
