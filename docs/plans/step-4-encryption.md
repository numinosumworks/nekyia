# Step 4: encryption

**Goal:** after the owner allows it, Nekyia opens HTTPS with certificates from a folder. A new certificate is used without a restart, and a damaged one leaves the old one working. Passing on unopened was built in step 3.

## Decisions

- **The encryption sits between the network and the flow.** The flow sees the same open data as without encryption, so the rules for hostile requests are the same ones.
- **A route that passes on unopened comes first.** Only when no `TLSRoute` fits the name, and the boundary allows HTTPS for it, does Nekyia open the connection.
- **The boundary is asked again for the name in the request.** That name must also be the one the encryption was made for. Otherwise the answer is 421, because one connection must not reach another name.
- **Certificates** are pairs in one folder: `NAME.crt` or `NAME.pem` with `NAME.key`, or a folder with `fullchain.pem` and `privkey.pem`, or with `tls.crt` and `tls.key`.
- **Before a certificate is used,** the key must belong to it, the date must be right, and it must have every name that the one before it had. Otherwise the old one stays, and the log says why.
- **Private keys are only in memory.** They are not copied to the data folder. After a restart with a damaged certificate, its names have no HTTPS until it is repaired.
- **Home network only (BL4):** Nekyia opens no HTTPS on a server that has a public IPv4 address of its own. It cannot see a port that the router forwards, so the warning at `https on` says that.
- **HTTP/1.1 only,** and TLS 1.3 only.

## Tasks

1. Certificates: find, check, choose by name, keep the old one
2. The encrypted connection in the network thread
3. Public addresses, 421, and the fault `CERTIFICATE_INVALID`
4. New parts of `tools/traffic-test.py`

## End check

`python3 tools/traffic-test.py target/nekyia` passes with HTTPS: a request, a download and an upload, a WebSocket, a renewed certificate, a damaged one, a wrong key, an expired one, and a request for another name on the same connection.
