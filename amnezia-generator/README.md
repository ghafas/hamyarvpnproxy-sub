# Hamyar AmneziaWG Generator

Independent AmneziaWG/WARP configuration generator hosted with the Hamyar MASQUE project.

Live page: https://ghafas.github.io/hamyarvpnproxy-sub/amnezia-generator/

This page is adapted from **DarknessShade/Amnezia-VPN-Config** under its MIT license. The upstream copyright and license are preserved in `LICENSE`.

## Features
- WARP account/config retrieval through the upstream public API worker pool with fallback.
- Dynamic endpoint list from `IP.txt`, plus manual endpoint override.
- Native AmneziaWG `.conf` output for AmneziaVPN, AmneziaWG, WG Tunnel and compatible clients.
- Junk packet presets and custom Jc/Jmin/Jmax.
- Amnezia 1.5 signature packets (I1-I5), plus the upstream 3.0/3.1 options.
- MTU selection, copy and file download.
- Browser-side configuration assembly; API workers are third-party services used to retrieve WARP registration data.

## Important
- The generator's public API workers and endpoint list are external dependencies; availability and rate limits can change.
- A generated file being syntactically valid does not guarantee that its endpoint is reachable on every ISP.
- Manual endpoint overrides the endpoint returned in the WARP profile. Use an IP:port that is actually reachable from your network.
- Keep generated `.conf` files private: they contain VPN credentials and private keys.

## Attribution
Original project: https://github.com/DarknessShade/Amnezia-VPN-Config
Original live page: https://darknessshade.github.io/Amnezia-VPN-Config/
