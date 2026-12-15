# Hamyar MASQUE Generator

A standalone static web app stored in the `masque-generator/` directory.

## GitHub Pages
If GitHub Pages is configured to publish the repository root from `main`, open:
`https://ghafas.github.io/hamyarvpnproxy-sub/masque-generator/`

## Current scope
- Persian-first responsive UI with an English toggle.
- Import and basic validation of WARP/usque JSON.
- MASQUE URI and JSON/template export.
- Browser-based HTTPS reachability checks and Cloudflare download throughput test.
- Operator profile selection for MCI, Irancell, Rightel, TCI, Shatel and other networks.

## Important limitations
- Static GitHub Pages cannot reliably register real WARP accounts when the registration API blocks browser CORS or rate-limits requests. No fake keys are generated.
- The current scanner does not perform raw ICMP, arbitrary TCP/UDP port scans, or MASQUE handshakes. Browser security restrictions prevent those tests from a static page. Results are explicitly described as browser reachability checks.
- Some client exports are templates, not guaranteed import-ready profiles. Validate against the target client's current MASQUE implementation before use.
- A proper operator-specific IP scanner requires a separate trusted backend/Cloudflare Worker with controlled probes and real TCP/UDP/MASQUE checks.

Never share private keys or account JSON publicly.
