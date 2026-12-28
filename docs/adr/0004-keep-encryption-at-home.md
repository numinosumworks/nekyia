# 0004. Use Blood's encryption only on the home network

- **Status:** Accepted
- **Date:** 2026-12-28

## Context

Blood's encryption is not audited and must not face the internet (BL4). Without opening HTTPS, Nekyia can only route by name, and every service needs its own certificate.

## Decision

Nekyia passes encrypted traffic on unopened. It can also open HTTPS on the home network, but only after the owner turns that on. It never listens on the public internet.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Pass on unopened, and open at home when the owner wants it | One wildcard certificate can serve every app, and the owner knows the risk | Unaudited encryption at home, and only TLS 1.3, so some older devices cannot connect |
| Only pass on unopened | Nekyia never sees the contents or a key | Routes only by name, and every service needs its own certificate |
| Use OpenSSL | Widely used, and works with older devices | C code in the part that reads outside data, which needs an exception to BL2 |

## Consequences

- Certificates come from a folder. Sigillum, the owner or another tool can put them there, and Nekyia uses a new one without a restart.
- A renewed certificate is also used during the emergency stop, because an expired one would stop the traffic.
- Access from outside the house needs a separate tool, such as a VPN.
- We look at this again when Blood's encryption is audited.
