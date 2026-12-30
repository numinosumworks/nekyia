# Step 6: Kubernetes

**Goal:** `sudo nekyia connect` connects a k3s cluster. Its routes are served inside the owner's boundary, and each route says in the cluster whether it is served. The official tests for the core of `HTTPRoute` and for passing on TLS run, and their result is saved.

## Decisions

- **The boundary stays the owner's file.** A `Gateway` in the cluster can only make it narrower. `build_table` already treats routes from files and from the cluster the same way, and nothing here decides it again.
- **Nekyia asks the cluster every three seconds** over one open connection, instead of watching it. It is less code, repairs itself, and a home cluster is small. A `shortcut:` comment names the limit.
- **Only what Nekyia needs is kept** of each object: its name, labels, `spec` and addresses. Annotations can hold secrets and are dropped before anything is saved.
- **The last lists are saved** in `saved/cluster.json` with a checksum, and served after a restart without the cluster. A damaged copy counts as none and is read again.
- **All lists or none:** when one of them cannot be read, the ones from before stay in use. Half of a cluster could send requests to the wrong service.
- **The account** may read `GatewayClass`, `Gateway`, `HTTPRoute`, `TLSRoute`, `ReferenceGrant`, `Service`, `EndpointSlice` and `Namespace`, and write the `status` of the first four. It cannot read a `Secret`. Writing the status of a `Gateway` goes further than the design says, see [decision 0006](../adr/0006-report-gateway-status.md).
- **`certificateRefs` of a Gateway** name a folder: the Secret `web/photos` stands for `web_photos` in the certificates folder. Without that folder, the Gateway says `InvalidCertificateRef`.
- **One address for all Gateways,** because a home server has one. `serve --gateway-address ADDRESS`, which can be repeated, gives each Gateway its own. The official tests need that, because their Gateways serve the same names on the same port.
- **`connect` works in two parts.** The command runs as the owner and uses `k3s kubectl` to make the account. Then it gives the address, the authority's certificate and the token to the running Nekyia through the socket, which takes them only from user 0. The token is never in a preview, log, report or argument of a program.
- **Traefik** is turned off with one file of its own, `/etc/rancher/k3s/config.yaml.d/nekyia.yaml`, and a restart of k3s. Removing that file turns it on again.
- **During the emergency stop,** the cluster is not read and `connect` is refused.

## Facts checked

- Blood's TLS client answers a `CertificateRequest` with an empty certificate, and the Kubernetes API server sends one (`pkg/tls/handshake/client.blood`).
- `parents` in a route's status is one list for all programs, so it is written together with the `resourceVersion` that was read. The cluster then refuses the write when somebody else was faster.
- On k3s 1.37.4, tried in a container: the Gateway API 1.7 comes as a chart of its own, `gateway-api-crd`, marked to be kept. The file `nekyia.yaml` with `disable+: [traefik]` and a restart removes Traefik within seconds, and the Gateway API and a route that was there stay. So Nekyia ships no copy of the Gateway API, and `connect` refuses a cluster without it.

## Tasks

1. Trimmed lists from JSON, the saved copy, and the cluster as a second source in the `Keeper`
2. Status of routes, Gateways and the class, worked out without a network
3. The client: a fake API server in Python plays the cluster, also a broken one
4. `connect`, `CLUSTER_UNREACHABLE`, and the cluster in `status` and `doctor`
5. `tools/cluster-test.py` on a real k3s: routes inside and outside the boundary, the cluster turned off, a restart, Traefik
6. `tools/conformance.sh` with the official tests, version 1.7.1, and the result in `docs/conformance/`

## End check

The workflow `cluster` passes on x86-64 and arm64, and the result of the official tests is saved, also when some fail.
