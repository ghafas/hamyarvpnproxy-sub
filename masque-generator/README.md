# Hamyar MASQUE Generator

A Persian-first static web app published from:

https://ghafas.github.io/hamyarvpnproxy-sub/masque-generator/

## Implemented

- Hiddify Core WARP endpoint export using `type: warp`, `mode: masque`, and MASQUE enabled.
- Device registration is delegated to Hiddify Core on the user's device. The static website does not collect or store account credentials.
- MASQUE transport selection: automatic (H3 with H2 fallback), H3 only, or H2 only.
- Hiddify endpoint scanner enabled in the generated profile. The compatible client performs real protocol-level endpoint probing and failover on the user's current network, with per-network scoring/cache.
- MTU and DNS profile options.
- JSON download and clipboard export.
- QR display generated locally in the browser, plus local browser history (up to 30 profiles).
- Operator label for organizing profile names and local tests.
- Browser HTTPS request checks and Cloudflare download throughput test.
- Client compatibility reference list, OS filter, Persian/English labels and light/dark theme.

## Important technical boundaries

- The generated WARP endpoint relies on a compatible Hiddify Core build with MASQUE support (the `with_masque` build tag). Hiddify Core handles WARP device registration, endpoint selection and tunnel operation. The website itself does not register a Cloudflare device.
- The Hiddify scanner performs protocol-level probes from the client device and can score endpoints per network. This is the recommended real MASQUE scanner; it is not the same as the browser HTTPS check.
- GitHub Pages/browser JavaScript cannot perform arbitrary raw ICMP, unrestricted TCP/UDP port scans, or a complete QUIC/MASQUE handshake. Browser checks are not presented as proof of endpoint availability.
- The operator selector is metadata only. It cannot remotely identify MCI, Irancell, Rightel, TCI or Shatel reliably. The Hiddify scanner runs through the user's actual active connection, so the network path is naturally the one being tested.
- QR contents are generated in-browser. A large JSON profile may exceed practical QR capacity; use the JSON download in that case. Do not share profile data or private keys publicly.
- Local history uses browser localStorage on that device/browser only. Clearing site data removes it.
- Current verified machine-readable export is for Hiddify Core. Other clients shown in the compatibility directory are not promised an import-ready export until their exact schema and current MASQUE support have been verified. Xray-based clients and generic Clash formats must not be assumed to support MASQUE.
- The Hiddify profile may need to be imported into the app's supported configuration/profile interface. A JSON config is not a universal subscription link.

## References

- Hiddify WARP over MASQUE: https://hiddify.com/core/features/protocols/warp-masque/
- Hiddify WARP endpoint and registration: https://hiddify.com/core/features/protocols/warp/
- Hiddify app WARP settings: https://hiddify.com/app/How-to-use-WARP-on-Hiddify-App/

## Security

Private device keys and account JSON must remain local. Do not paste them into public issues, public repositories, or public QR services.
