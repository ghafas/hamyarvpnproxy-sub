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

## L×Box Android and WARP MASQUE export

The **خروجی Sing-box** tab includes an L×Box-specific WARP MASQUE link builder. First register a WARP MASQUE account inside L×Box (Servers → Get WARP → MASQUE → Register), then copy the generated `masque://` node link from the app and paste it into the builder's base-link field. Paste the healthy endpoint IPs (optionally with ports) from the site's scanner. The builder preserves the account's private key, server public-key pin and tunnel addresses, then rewrites only the endpoint, `vhttp` mode and node label. It emits one importable `masque://` link per endpoint, ready for L×Box.

The builder supports `vhttp=h3`, `vhttp=h2`, and `vhttp=auto` (H3 with H2 fallback on current L×Box cores). It accepts IPv4, domains, raw IPv6 (default port), and bracketed IPv6 with a port such as `[2606:4700::1]:443`. It does not register a new Cloudflare device or invent keys/addresses. The base link contains a private key: processing happens in the browser page, but the generated links and TXT file are secrets. Never publish them in a public subscription or channel.

Recommended Android client: [L×Box on Google Play](https://play.google.com/store/apps/details?id=com.leadaxe.lxbox) or [GitHub Releases](https://github.com/Leadaxe/LxBox/releases/latest). L×Box bundles the Leadaxe sing-box-lx core and supports Cloudflare WARP over MASQUE. Registering inside the app is the safest way to create the account because the private key is generated and retained on the phone.

The separate standard MASQUE client section is for RFC 9484 / CONNECT-IP servers, not Cloudflare WARP. Do not confuse its `masque-client` schema with the Cloudflare-specific L×Box `masque` profile.

## How WARP registration works

The website does **not** create or register a Cloudflare device and does not generate private keys. For L×Box, open Servers → Get WARP → Transport: MASQUE → Register; L×Box generates the ECDSA key pair on the phone and registers directly with Cloudflare. For Hiddify, registration and key handling are performed by its compatible core on the device.

The L×Box link builder is only for an already-registered MASQUE account when the user has its MASQUE private/public DER keys and tunnel IP addresses. The link contains a private key, so keep it private. The safest and simplest route is to use L×Box's built-in Get WARP flow and avoid exporting keys at all.

The Hiddify profile remains a separate Hiddify Core configuration with its own WARP endpoint schema. Do not import Hiddify's `type: "warp"` endpoint into L×Box, or an L×Box `masque://` link into an unrelated client unless that client explicitly supports it.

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

Only clients with a real execution path for one of the generated tunnel types are shown in the client section:

- **Hiddify:** direct full-profile JSON export for WARP Auto, MASQUE, WireGuard and AmneziaWG, using a compatible Hiddify Core build.
- **Usque:** independent Cloudflare WARP MASQUE client. It registers its own device and writes its own local config; it does not import or reproduce the Hiddify profile. Setup scripts are provided for desktop environments.
- **AmneziaWG / AmneziaVPN:** imports native AmneziaWG `.conf` files generated by the integrated AmneziaWG builder. This is a separate configuration flow, not a conversion of the Hiddify WARP profile.

Generic V2Ray/Xray, Clash/Mihomo, Shadowrocket, Streisand, and plain WireGuard clients are intentionally omitted from the compatible-client directory: this builder does not generate their native formats for the WARP MASQUE profile.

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

- **Hiddify Core:** the main builder exports the complete Hiddify Core JSON for WARP Auto, MASQUE, WireGuard or AmneziaWG modes. This is the only full export generated from the main builder because WARP registration, device keys, endpoint selection and failover are handled by Hiddify Core.
- **Usque:** setup scripts for Windows and Linux/macOS install/run the independent Usque client. Usque registers its own Cloudflare device and creates its own local config; Hiddify JSON cannot be imported as a Usque config.
- **AmneziaWG / AmneziaVPN:** use the integrated AmneziaWG tab to create a native `.conf` file. This is a separate registration/configuration flow, not a conversion of the Hiddify Auto/MASQUE profile.
- No fake YAML, V2Ray links, or standard WireGuard files are generated for formats that cannot represent the WARP endpoint and its runtime registration.

Client download links point to official project release pages or official app stores. The site does not mirror installer binaries.
