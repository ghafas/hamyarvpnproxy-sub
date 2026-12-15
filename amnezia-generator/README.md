# Hamyar AmneziaWG Generator

Independent AmneziaWG/WARP configuration generator hosted with the Hamyar MASQUE project.

Live page: https://ghafas.github.io/hamyarvpnproxy-sub/amnezia-generator/

This page is adapted from **DarknessShade/Amnezia-VPN-Config** under its MIT license. The upstream copyright and license are preserved in `LICENSE`.

## Features
- WARP account/config retrieval through the upstream public API worker pool with fallback.
- Dynamic endpoint list from `IP.txt`, plus manual endpoint override.
- Native AmneziaWG `.conf` output for AmneziaVPN, AmneziaWG, WG Tunnel and compatible clients.
- Junk packet presets and custom Jc/Jmin/Jmax.
- Amnezia 1.5 signature packets (I1-I5), plus 3.0/3.1 timing options.
- WARP-safe defaults: H1-H4/S1-S4 remain standard; ContentPaddingAddition and RandomTrailers are disabled because Cloudflare's WARP peer cannot be configured to match them. DisableCookies is an optional client-side setting.
- MTU selection, copy and file download.
- Browser-side configuration assembly; API workers are third-party services used to retrieve WARP registration data.

## Important
- The generator's public API workers and endpoint list are external dependencies; availability and rate limits can change.
- A generated file being syntactically valid does not guarantee that its endpoint is reachable on every ISP.
- The 3.0/3.1 controls are limited to WARP-compatible client-side settings. Do not enable server-dependent padding, header protection, or random trailers for Cloudflare WARP.
- Manual endpoint overrides the endpoint returned in the WARP profile. Use an IP:port that is actually reachable from your network.
- Keep generated `.conf` files private: they contain VPN credentials and private keys.

## Attribution
Original project: https://github.com/DarknessShade/Amnezia-VPN-Config
Original live page: https://darknessshade.github.io/Amnezia-VPN-Config/
