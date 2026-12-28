# HamyarVPNProxy subscriptions

Automatically collect and publish proxy configurations from the public Telegram channels [@SOSkeyNET](https://t.me/SOSkeyNET), [@meliproxyy](https://t.me/meliproxyy), [@persianvpnhub](https://t.me/persianvpnhub), [@oneclickvpnkeys](https://t.me/oneclickvpnkeys), [@VPNBaz](https://t.me/VPNBaz), [@surfboardv2ray](https://t.me/surfboardv2ray), and public feeds [OpenProxyList](https://raw.githubusercontent.com/roosterkid/openproxylist/main/V2RAY_RAW.txt), [Shadowmere](https://shadowmere.xyz/api/b64sub/), and [Patterniha](https://raw.githubusercontent.com/patterniha/Free-Configs/main/configs.txt), and [Kizyak](https://raw.githubusercontent.com/Maskkost93/kizyak-vpn-4.0/refs/heads/main/kizyakbeta8.txt), [Sub Checker Creator](https://raw.githubusercontent.com/hamedp-71/Sub_Checker_Creator/refs/heads/main/final.txt), [Shadows Back](https://shadows-back.pages.dev/), and [Lantern](https://lantern.darkpx.workers.dev/sub).

## Independent VPN services

- VPN Gate OpenVPN profile bundle (ZIP, one independent `.ovpn` file per server): https://ghafas.github.io/hamyarvpnproxy-sub/vpn-gate-profiles.zip
- VPN Gate server metadata (JSON): https://ghafas.github.io/hamyarvpnproxy-sub/vpn-gate/servers.json
  These links appear in the main dashboard under **Subscriptions** and refresh with the scheduled workflow. OpenVPN profiles are not VLESS/VMess subscription links.

## Subscription links

Base URL: https://ghafas.github.io/hamyarvpnproxy-sub/

### Combined subscriptions
- All supported protocols (Base64; multi-protocol clients only): https://ghafas.github.io/hamyarvpnproxy-sub/all.txt
- Xray-core-compatible protocols only (Base64): https://ghafas.github.io/hamyarvpnproxy-sub/xray.txt
- Xray-core-compatible protocols only (plain text): https://ghafas.github.io/hamyarvpnproxy-sub/xray-plain.txt
- All supported protocols (plain text): https://ghafas.github.io/hamyarvpnproxy-sub/all-plain.txt
- All protocols except Shadowsocks (Base64): https://ghafas.github.io/hamyarvpnproxy-sub/all-no-ss.txt
- All protocols except Shadowsocks (plain text): https://ghafas.github.io/hamyarvpnproxy-sub/all-no-ss-plain.txt
- Clash / Mihomo configuration: https://ghafas.github.io/hamyarvpnproxy-sub/clash.yaml
- Surfboard / Surge-compatible managed profile: https://ghafas.github.io/hamyarvpnproxy-sub/surfboard.conf (only protocols/transports supported by Surfboard are exported; refresh interval 3 hours).
- Iran Direct routing rules for Xray / v2ray (routing snippet): https://ghafas.github.io/hamyarvpnproxy-sub/xray-iran-routing.json
- Iran IP rule-provider for Clash / Mihomo: https://ghafas.github.io/hamyarvpnproxy-sub/clash-iran-rules.yaml
- **Universal Sing-box JSON (recommended for Sing-box-compatible apps, including AsteriskBOX): https://ghafas.github.io/hamyarvpnproxy-sub/singbox.json**
- Connection-tested configurations: https://ghafas.github.io/hamyarvpnproxy-sub/tested.txt
- Real download-speed-tested configurations: https://ghafas.github.io/hamyarvpnproxy-sub/speedtest.txt
- Fast configurations (measured at 5 Mbps or above): https://ghafas.github.io/hamyarvpnproxy-sub/fast.txt
- Top 10 by measured download score: https://ghafas.github.io/hamyarvpnproxy-sub/top10.txt
- Top 25 by measured download score: https://ghafas.github.io/hamyarvpnproxy-sub/top25.txt
- Speed-ranked Sing-box profile (up to 10 nodes shortlisted by measured download score; runtime urltest still selects by latency): https://ghafas.github.io/hamyarvpnproxy-sub/singbox-speed-ranked.json
- Download-speed history (latest 56 scheduled snapshots): https://ghafas.github.io/hamyarvpnproxy-sub/speed-history.json
- Latest real speed report with per-node Mbps and stability: https://ghafas.github.io/hamyarvpnproxy-sub/speedtest.json
- Latest connection report: https://ghafas.github.io/hamyarvpnproxy-sub/tested.json
- TLS/REALITY-tested nodes (no explicit certificate bypass; not a trust guarantee): https://ghafas.github.io/hamyarvpnproxy-sub/secure.txt
- Top 100 plain-text list: https://ghafas.github.io/hamyarvpnproxy-sub/top100-plain.txt

### Protocol-specific subscriptions (Base64)
- [VLESS](https://ghafas.github.io/hamyarvpnproxy-sub/vless.txt)
- [VMess](https://ghafas.github.io/hamyarvpnproxy-sub/vmess.txt)
- [Trojan](https://ghafas.github.io/hamyarvpnproxy-sub/trojan.txt)
- [Shadowsocks](https://ghafas.github.io/hamyarvpnproxy-sub/ss.txt)
- [ShadowsocksR](https://ghafas.github.io/hamyarvpnproxy-sub/ssr.txt)
- [Hysteria](https://ghafas.github.io/hamyarvpnproxy-sub/hysteria.txt)
- [Hysteria2](https://ghafas.github.io/hamyarvpnproxy-sub/hysteria2.txt)
- [TUIC](https://ghafas.github.io/hamyarvpnproxy-sub/tuic.txt)
- [WireGuard](https://ghafas.github.io/hamyarvpnproxy-sub/wireguard.txt)
- [SOCKS](https://ghafas.github.io/hamyarvpnproxy-sub/socks.txt)

## Hamyar WARP, WireGuard and MASQUE subscriptions

Dedicated feed page: https://ghafas.github.io/hamyarvpnproxy-sub/warp/

These are independently published Hamyar links. The scheduled site workflow refreshes the source feeds and keeps the previous published copy if a source is temporarily unavailable.

### WARP endpoints with a measured non-Iran exit

- Endpoint list (IP:Port): https://ghafas.github.io/hamyarvpnproxy-sub/warp/non-iran-endpoints.txt
- Full report (exit country, edge node, tunnel loss and measured download speed): https://ghafas.github.io/hamyarvpnproxy-sub/warp/non-iran-report.json

A weekly GitHub Actions job uses WARPSCOUT to establish real WARP tunnels, read the country seen by external services, check tunnel durability and measure download speed. Only endpoints with a known exit country other than Iran, zero measured packet loss and a successful speed sample are published. The scanner's temporary WARP account and private keys remain on the ephemeral runner; they are not published in the repository. The reported country is measured from GitHub's runner and can differ when the endpoint is used from another ISP or country, so verify the exit country on the target network. This list contains endpoints, not ready-made credentials or a complete Hiddify/Sing-box configuration.

- WireGuard / WARP URI list: https://ghafas.github.io/hamyarvpnproxy-sub/warp/wireguard.txt
- Combined MASQUE URI list: https://ghafas.github.io/hamyarvpnproxy-sub/warp/masque.txt
- Xray WireGuard profile: https://ghafas.github.io/hamyarvpnproxy-sub/warp/xray-wireguard.json
- Xray MASQUE profile: https://ghafas.github.io/hamyarvpnproxy-sub/warp/xray-masque.json
- sing-box WireGuard profile: https://ghafas.github.io/hamyarvpnproxy-sub/warp/singbox-wireguard.json
- sing-box MASQUE profile: https://ghafas.github.io/hamyarvpnproxy-sub/warp/singbox-masque.json
- sing-box WireGuard with Iran routing rules: https://ghafas.github.io/hamyarvpnproxy-sub/warp/singbox-wireguard-iran.json
- sing-box MASQUE with Iran routing rules: https://ghafas.github.io/hamyarvpnproxy-sub/warp/singbox-masque-iran.json
- Clash / Mihomo WireGuard profile: https://ghafas.github.io/hamyarvpnproxy-sub/warp/clash-wireguard.json
- Clash / Mihomo MASQUE profile: https://ghafas.github.io/hamyarvpnproxy-sub/warp/clash-masque.json
- Throne MASQUE profile: https://ghafas.github.io/hamyarvpnproxy-sub/warp/throne-masque.json
- AWG 3.1 archive (if available): https://ghafas.github.io/hamyarvpnproxy-sub/warp/amneziawg-awg31.zip

The WireGuard text feed contains share URIs and is not a conventional .conf file. The AWG ZIP is a tools archive, not a subscription. Compatibility depends on the client/core build; MASQUE and custom AmneziaWG options are not supported by every client. These feeds are not live-health guarantees. Cloudflare WARP does not guarantee a selectable foreign exit country.

### Recommended clients and tools

- Hiddify: https://github.com/hiddify/hiddify-app/releases/latest
- v2rayNG (Android): https://github.com/2dust/v2rayNG/releases/latest
- NekoBox for Android: https://github.com/MatsuriDayo/NekoBoxForAndroid/releases/latest
- Throne: https://github.com/throneproj/Throne/releases/latest
- AmneziaVPN: https://github.com/amnezia-vpn/amnezia-client/releases/latest
- WG Tunnel: https://github.com/zaneschepke/wgtunnel/releases/latest
- Mihomo Party: https://github.com/mihomo-party-org/mihomo-party/releases/latest
- sing-box-lx (MASQUE / AmneziaWG-capable builds): https://github.com/Leadaxe/sing-box-lx/releases
- Xray-core (MASQUE-capable versions): https://github.com/XTLS/Xray-core/releases/latest
- WarpScout (endpoint scanner and config exporter): https://github.com/vernette/warpscout/releases
- CF WARP Converter: https://github.com/juerson/cfwarp-converter
- WARP MASQUE Docker: https://github.com/akumaginkou/warp-masque

## Iran Direct routing (Split Tunneling)

The generated Android Sing-box profiles route `.ir` domains directly and do not depend on a remote `iran-ip` rule-set, so service startup does not need to download an IP-range file from raw.githubusercontent.com. Iranian IP-prefix routing is not included in the self-contained Sing-box mobile profile. Clash/Mihomo and Xray exports use the Iran IP lists when available and fall back to `.ir` domain-only routing if the source is temporarily unreachable. Xray cannot carry routing policy inside ordinary VLESS/VMess/Trojan share links, so use the separate `xray-iran-routing.json` rules in your Xray client's `routing.rules` and make sure the direct freedom outbound is tagged `direct`. These lists are based on announced/geolocated prefixes and are not a guarantee that every Iranian service is covered; some services use foreign CDNs or non-Iranian IPs. Check your banking app after enabling the rules.

## One universal Sing-box link

Use this same URL in Sing-box-compatible apps, including AsteriskBOX:

`https://ghafas.github.io/hamyarvpnproxy-sub/singbox.json`

It is a full Sing-box JSON configuration containing the server `outbounds`, Android TUN inbound, proxy route, and automatic latency-based selector. AsteriskBOX's importer reads the `outbounds` from this JSON and creates its own VPN service and proxy groups; after importing there, choose the desired protocol group (for example `vless`) in **Global selector**, not `Direct`.

Some apps offer different import modes (remote profile/config versus node subscription). Choose the Sing-box JSON/remote-config import mode. The separate legacy app-specific JSON files are no longer the recommended links.

**Automatic selection limitation:** the built-in `urltest` measures reachability/latency with a small HTTP response, not sustained download throughput. Real download-speed-based selection requires a bounded download test through each candidate tunnel on the user's device and network. A static subscription file cannot measure that accurately.

## How to add another Telegram channel

To add a new public Telegram channel to the collector:

1. Open the [`src/build_subscriptions.py` file](https://github.com/ghafas/hamyarvpnproxy-sub/blob/main/src/build_subscriptions.py) in this repository.
2. Find the `CHANNELS` line near the top of the file. It currently looks like this:

```python
CHANNELS = ("SOSkeyNET", "meliproxyy", "persianvpnhub", "oneclickvpnkeys", "VPNBaz", "surfboardv2ray")
```

3. Add the channel's username inside the parentheses, without `@`, and put it in quotation marks. Separate names with commas. For example, to add `@NewVPNChannel`:

```python
CHANNELS = ("SOSkeyNET", "meliproxyy", "persianvpnhub", "NewVPNChannel")
```

4. Save the change with **Commit changes** on GitHub. You can do this directly in the browser; no need to download the project.
5. To run an update immediately, open the repository's **Actions** tab, select the subscription update workflow, and choose **Run workflow** if that option is available. Otherwise, the scheduled workflow checks for updates every three hours.

### What kind of channels work?

- The channel must be public and its posts must be readable on Telegram's web preview.
- The collector looks for supported proxy links in ordinary message text, inline code, multiline code blocks, and direct links.
- Write only the channel username in `CHANNELS`, not the full `https://t.me/...` address.
- Private channels, invitation-only posts, and content that Telegram does not expose publicly cannot be collected by this method.

## Update and compatibility

GitHub Actions refreshes the subscriptions every three hours and can also be started manually from the Actions tab. The collector scans up to 200 Telegram history pages per channel and keeps up to 300 unique configurations per protocol after merging all sources.

The `all.txt` and `all-plain.txt` feeds are multi-protocol combined feeds and are intended only for clients that support every protocol present in the list. For Xray-core clients, use the dedicated `xray.txt` / `xray-plain.txt` feeds, which contain VLESS, VMess, Trojan, and Shadowsocks only. The main multi-protocol combined subscriptions use a broad-compatibility profile: they retain the discovered proxy nodes while omitting optional transport extensions that are not supported consistently across client cores. In particular, unsupported TCP/UDP `merge` entries are removed from the `fm` (finalmask) parameter, while other finalmask entries and the rest of each proxy URI are preserved. This is a client-independent compatibility normalization, not an app-specific subscription. The canonical per-protocol feeds retain the original source URIs. The dedicated `ss.txt` feed remains available separately. The no-SS feeds remove the `ss://` protocol while retaining other protocols, including SSR.

The Clash/Mihomo YAML is generated from supported protocols. Some protocol URI variants or unsupported Shadowsocks methods may be skipped if they cannot be translated safely.

**Separate test stages:** First, up to 10 candidates per protocol are tested for real tunnel connectivity and published to `tested*.txt`/`tested.json`. Then a separate stage samples up to 10 connection-passed candidates per protocol and performs three HTTPS downloads through each candidate's own Sing-box tunnel (default 1.5 MB per sample, minimum accepted 1.2 MB). Results are published separately to `speedtest*.txt`, `speedtest.json`, `top10.txt`, `top25.txt`, and `top-<protocol>.txt`. `fast.txt` requires a median measured throughput of at least 5 Mbps. Ranking uses median throughput multiplied by (0.85 + 0.15 × stability ratio). These are bounded samples, not exhaustive tests of every collected node. The canonical `all*.txt` and protocol feeds are not filtered by either test. Results depend on GitHub runner location, congestion, and the test endpoint. The default Clash/Mihomo AUTO and Sing-box urltest groups still use latency/reachability checks, not sustained download throughput. The additional `singbox-speed-ranked.json` profile narrows the Sing-box urltest pool to up to 10 candidates with the best recent measured download scores; runtime selection within that shortlist is still latency-based, not a live throughput benchmark. `speed-history.json` retains up to 56 scheduled snapshots (approximately seven days at the three-hour schedule), using a hash of each exact share URI as its history identity. Proxy availability and performance vary by network and location.


The collector reads proxy URIs from ordinary message text, inline code, multiline code blocks, direct Telegram links, and Base64/plain-text public subscription feeds (OpenProxyList, Shadowmere, Patterniha, and Kizyak).


## Four-stage pipeline safeguards

- Previously published per-protocol feeds are restored as a fallback source before collection, so temporary source outages do not immediately erase old candidates.
- Fresh sources are merged before the previous-published fallback; duplicates are removed and the current per-protocol cap remains 300.
- A validation stage checks Base64/plain-text parity, uniqueness, health counts, and generated Clash/Sing-box structure before live tests.
- The dashboard is generated from actual collection and test reports in a responsive Persian right-to-left layout.
- Download-speed results are measured on GitHub-hosted runners and must not be interpreted as the speed on MCI, Irancell, TCI, Shatel, or a user's own network.
