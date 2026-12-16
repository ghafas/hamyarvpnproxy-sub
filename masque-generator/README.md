# Hamyar MASQUE Lab

Live site: https://ghafas.github.io/hamyarvpnproxy-sub/masque-generator/

This is the unified Hamyar VPN configuration workspace. The AmneziaWG generator is integrated as the **سازنده AmneziaWG** tab (implemented in `amnezia.html`); the legacy `/amnezia-generator/` URL redirects here.

A Persian-first static web app for preparing and managing Cloudflare WARP over MASQUE profiles for compatible Hiddify Core builds.

## Implemented in the static site

- Hiddify Core endpoint configuration using `type: "warp"`, `mode: "masque"`, `masque.enabled`, and `masque.vhttp`.
- Transport profiles: `auto`, `h3`, and `h2`.
- WARP Auto handshake race across WireGuard, AmneziaWG and MASQUE; the fastest successful handshake is selected, then the scanner handles failover.
- Scanner noise search with selectable `dns-google`, `dns-cloudflare`, `quic-mimic`, `sip`, `stun`, `xray-random`, and `quic` presets.
- Optional fake-packet noise (`quic`, `raw`, or default mode), custom scan ports/CIDRs, max RTT, probe timeout, scan count/concurrency, fallback IPs, WARP+ license key, MASQUE SNI, QUIC keepalive, reconnect delay, MTU discovery and TLS ClientHello fragmentation for HTTP/2.
- Live IPv4 prefix lookup by country (Iran, Germany, Netherlands, US, Turkey, Finland, UK, France, Russia and Singapore) using RIPEstat Country Resource List.
- Live IPv4 prefix lookup by Iranian ISP ASN for MCI, Irancell, Rightel, TCI, Shatel, Shatel Mobile, Asiatech, Respina, Pishgaman and MobinNet using RIPEstat announced-prefixes data. Selected prefixes are reference-only and can be copied or downloaded; they are not appended to the WARP scanner CIDR list.
- Import a Hiddify Core JSON with existing outbounds and chain WARP through a selected VLESS/Reality/Trojan/Shadowsocks or other outbound tag (`detour`). Sensitive chained profiles are not written to local history.
- Manual WARP endpoint override (`server` and `server_port`); the scanner is disabled when a fixed endpoint is selected.
- Hiddify endpoint scanner toggle, MTU, DNS, unique scanner identifier, and cache configuration.
- Scanner intensity presets (stable, balanced, deep) that tune probe count, concurrency, timeout and acceptable RTT.
- Reusable per-operator settings saved locally for MCI, Irancell, Rightel, TCI, Shatel and other labels; users can save/load their own empirically tested scanner/noise values. The site does not auto-detect the carrier.
- Country and ISP ASN prefix lists are reference-only and can be copied/downloaded; they are not Cloudflare WARP endpoint ranges and are intentionally not appended to the WARP scanner CIDRs.
- Extended structural validation for endpoint tags, route target, MTU, scanner CIDRs/ports, detour references and manual endpoint/scanner conflicts.
- Three-pass Cloudflare download benchmark with median/average throughput, saved local comparison history, and health-report export. Run it after enabling the profile in Hiddify; it measures the current browser route, not a particular endpoint IP.
- QR generation remains available for supported profile sizes; large JSON profiles should be transferred as files.
- One-click generation of six WARP profiles: Auto, MASQUE Auto, MASQUE H2, MASQUE H3, WireGuard, and AmneziaWG.
- Optional WARP+ license key and custom MASQUE server name.
- JSON download, clipboard copy, and locally generated QR when the QR library is available.
- Local profile history, load/delete, compare settings, and JSON restore.
- Browser HTTPS reachability checks and Cloudflare download throughput test.
- Basic troubleshooting guidance.
- Client compatibility directory with OS filter and explicit caveats.
- Local health report export without profile secrets.
- AES-GCM encrypted local backup and restore using Web Crypto.
- Light/dark theme and service-worker offline shell caching.

## How WARP registration works

The website does **not** create or register a Cloudflare device. The generated profile delegates WARP device registration, key handling, MASQUE tunnel operation, endpoint scanning, and failover to Hiddify Core on the user's device. Use a Hiddify Core build that includes the required tunnel features: `with_masque` for MASQUE, `with_awg` for AmneziaWG, and `with_wireguard` for WireGuard. Standard Hiddify builds normally include these features.

The generated profile is a sing-box/Hiddify Core configuration with an `endpoints` entry and route. It is not a universal subscription URL and should be imported only through a compatible Hiddify Core workflow.

## Testing boundaries

- Hiddify Core's MASQUE scanner performs protocol-level endpoint probes from the actual device/network and can remember scores per network.
- Browser checks use HTTPS requests only. Due to browser security restrictions they cannot perform arbitrary ICMP, unrestricted TCP/UDP scans, or a genuine QUIC/MASQUE handshake.
- The browser download benchmark performs three best-effort downloads and reports median/average throughput. Run it after enabling the profile in Hiddify; it measures the current browser route, not an individual Endpoint. CORS, filtering, cache, and server load can affect results.
- Hiddify Core's scanner ranks endpoints by handshake success/score and RTT, not by bulk download throughput. A real per-endpoint throughput ranking would require a supported Hiddify Core control/measurement interface or a separately operated probe service; this static page does not claim to provide one.
- The builder's operator field is a manual report label. Per-operator scanner/noise settings can be saved and loaded locally after testing on that carrier; they are user-maintained profiles, not automatic network detection or pre-validated carrier tuning.
- Country and ISP ASN prefix results are reference data only. They are not Cloudflare WARP endpoint ranges and must not be used as `scanner.cidrs`; the UI therefore only offers copy/download for those lists.
- Country and ASN prefix retrieval requires a working connection to RIPEstat and browser access to its API (including CORS). If the API is unavailable, manual CIDR entry remains available. The selector imports IPv4 prefixes only; it does not scan every address inside a large prefix in the browser.
- Operator selection is a manual label for reports. The site does not infer the current carrier, and scanner intensity presets are generic rather than empirically tuned per operator.
- Persistent uptime, packet-loss, jitter, and cross-operator measurements require a separately operated probe service or repeated measurements from the user's device. The static page does not invent these measurements.

## Integrated AmneziaWG generator

Native AmneziaWG `.conf` generation (AmneziaVPN / WG Tunnel) is available in the **سازنده AmneziaWG** tab on this page. Its standalone app is `amnezia.html`; `IP.txt` is bundled alongside it. The former `/amnezia-generator/` URL redirects to the unified MASQUE site.

## Compatibility

The machine-readable JSON generated by this project is a Hiddify Core configuration. Native AmneziaWG `.conf` generation for AmneziaVPN / WG Tunnel is handled by the integrated AmneziaWG tab. Throne, Usque, Xray-based apps, Clash/Mihomo clients, Shadowrocket, and Streisand are listed for reference only; their importability depends on their current engine, version, and exact MASQUE support. Do not assume a generic Xray or Clash profile supports WARP MASQUE.

## Local data and security

- Profile history and test history remain in this browser's localStorage.
- Encrypted backups use PBKDF2 key derivation and AES-GCM. The backup password is not recoverable; losing it means losing access to that backup.
- The QR code contains the entire profile JSON and must be treated as private.
- The generated WARP device key is managed by Hiddify Core, not this static website. Never publish private keys or account JSON.
- Clearing site data or using the in-page wipe action removes local history.

## References

- Hiddify WARP over MASQUE: https://hiddify.com/core/features/protocols/warp-masque/
- Hiddify WARP endpoint, registration, and scanner: https://hiddify.com/core/features/protocols/warp/
- Hiddify scanner behavior: https://hiddify.com/core/features/protocols/warp-scanner/
- Hiddify Core guide: https://hiddify.com/core/

## Client-specific outputs and downloads

- **Hiddify Core:** the main builder exports the complete Hiddify Core JSON for WARP Auto, MASQUE, WireGuard or AmneziaWG modes. This is the only full export generated from the main builder because the WARP device registration and endpoint lifecycle are handled by Hiddify Core.
- **AmneziaVPN / AmneziaWG:** use the integrated AmneziaWG tab to create a native `.conf` file. This is a separate registration/configuration flow, not a byte-for-byte conversion of the Hiddify Auto/MASQUE profile.
- **Usque:** the client downloads section provides local setup scripts for Linux/macOS and Windows. Usque registers the device and creates its own `config.json` on the user's machine; Hiddify JSON cannot be imported as a Usque config. The script keeps an existing `config.json` and launches the local SOCKS5 mode.
- **WireGuard:** only standard WireGuard `.conf` files work. WARP MASQUE/Auto endpoint JSON and AmneziaWG-specific parameters cannot be converted into a valid standard WireGuard profile without the corresponding device keys and registration data.
- **Throne, v2rayNG/v2rayN, Shadowrocket, Streisand, FlClash, Clash Verge Rev and Mihomo Party:** official download links are listed, but the page explicitly does not claim that they can import the generated Hiddify WARP endpoint. Their ordinary V2Ray/Clash formats are not equivalent to Hiddify's WARP endpoint schema.
- Client download links point to official project release pages or official app stores. The site does not mirror installer binaries.
