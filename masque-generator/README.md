# Hamyar MASQUE Lab

Live site: https://ghafas.github.io/hamyarvpnproxy-sub/masque-generator/

A Persian-first static web app for preparing and managing Cloudflare WARP over MASQUE profiles for compatible Hiddify Core builds.

## Implemented in the static site

- Hiddify Core endpoint configuration using `type: "warp"`, `mode: "masque"`, `masque.enabled`, and `masque.vhttp`.
- Transport profiles: `auto`, `h3`, and `h2`.
- Hiddify endpoint scanner toggle, MTU, DNS, unique scanner identifier, and cache configuration.
- One-click generation of auto/H3/H2 test profiles.
- JSON download, clipboard copy, and locally generated QR when the QR library is available.
- Local profile history, load/delete, compare settings, and JSON restore.
- Browser HTTPS reachability checks and Cloudflare download throughput test.
- Basic troubleshooting guidance.
- Client compatibility directory with OS filter and explicit caveats.
- Local health report export without profile secrets.
- AES-GCM encrypted local backup and restore using Web Crypto.
- Light/dark theme and service-worker offline shell caching.

## How WARP registration works

The website does **not** create or register a Cloudflare device. The generated profile delegates WARP device registration, key handling, MASQUE tunnel operation, endpoint scanning, and failover to Hiddify Core on the user's device. Use a Hiddify Core build that includes MASQUE support (the `with_masque` build tag).

The generated profile is a sing-box/Hiddify Core configuration with an `endpoints` entry and route. It is not a universal subscription URL and should be imported only through a compatible Hiddify Core workflow.

## Testing boundaries

- Hiddify Core's MASQUE scanner performs protocol-level endpoint probes from the actual device/network and can remember scores per network.
- Browser checks use HTTPS requests only. Due to browser security restrictions they cannot perform arbitrary ICMP, unrestricted TCP/UDP scans, or a genuine QUIC/MASQUE handshake.
- The browser download test is a best-effort throughput sample. It may fail because of CORS, filtering, or network conditions, and measures the route currently used by the browser.
- The operator selector is report metadata only. It does not identify the ISP or simulate MCI, Irancell, Rightel, TCI, or Shatel conditions.
- Persistent uptime, packet-loss, jitter, and cross-operator measurements require a separately operated probe service or repeated measurements from the user's device. The static page does not invent these measurements.

## Compatibility

The only machine-readable output generated as an import-ready profile by this project is for Hiddify Core. Throne, Usque, Xray-based apps, Clash/Mihomo clients, Shadowrocket, and Streisand are listed for reference only; their importability depends on their current engine, version, and exact MASQUE support. Do not assume a generic Xray or Clash profile supports WARP MASQUE.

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
