# Nekyia design

2026-12-28 · Miguel Martens

Approved by the owner on 28 December 2026. The main choices, and why they were made, are also in the [decision records](adr/README.md).

## Goal

Nekyia is a small gateway for homelabs. It gives your services names on the home network and decides what gets through, and an AI agent sets it up and keeps it working.

- **Who it is for:** one person with a home server or a small k3s cluster, and an AI agent that does the work.
- **Why it is worth building:** existing gateways are made for people who know their settings. Nekyia lets an agent say “make this service reachable under this name”, while the owner decides which names and ports may be open at all.
- **Success:** the owner says “make my photo app reachable at photos.home.example”, and it works without the owner editing a file.
- **Failure, even if it works:** an agent can open a port or name the owner never allowed, or nobody can find out why a request failed.

Nekyia is written in Blood and follows the [rules for Blood projects](https://github.com/numinosumworks/.github/blob/main/blood/rules.md). Rule numbers such as S1 refer to that document. It is not meant for production, large companies or direct use on the public internet.

## What it does

The first version routes web traffic on the home network, with or without Kubernetes.

| In the first version | Left out |
| --- | --- |
| Routes by name, path and header (`HTTPRoute`) | Direct use on the public internet |
| Passes encrypted traffic on unopened (`TLSRoute`) | Requesting certificates, which is Sigillum’s work |
| Opens HTTPS with a certificate from Sigillum or from the owner | Sign-in pages and user accounts |
| WebSockets and long streams, for apps such as home dashboards | Traffic between services inside the cluster (service mesh) |
| Reads routes from files or from a Kubernetes cluster | Raw TCP and UDP routes |
| Explains why a request failed | Attack filtering, such as a web application firewall |
| Runs on Linux, x86-64 and arm64 | Running on Windows or macOS |

**Later:** a terminal interface that looks and works like the one of Tinctura.

## How it works

Every route passes the owner’s boundary before any traffic follows it.

```mermaid
flowchart LR
    agent["AI agent<br>Adds and repairs routes"] --> routes
    owner["Owner<br>Allows names and ports"] --> boundary
    devices["Your devices<br>Phone, laptop, TV"] --> traffic
    cluster["Kubernetes cluster<br>Optional source of routes"] --> routes
    subgraph nekyia["Nekyia, one program"]
        routes["Routes<br>One list, whatever the source"] --> boundary
        boundary["Boundary, permissions and log<br>Refuses what is not allowed"] --> traffic
        traffic["Traffic<br>Passes requests on as they arrive"]
    end
    traffic --> services["Your services<br>Photos, media, dashboards"]
```

- **The boundary** is the list of names and ports the owner allows, for example everything under `home.example` on ports 80 and 443. In the Gateway API this is the `Gateway` with its listeners.
- **Routes** say which name goes to which service. An agent may add and change them inside the boundary.
- **A route outside the boundary is not served,** even when it was added straight to the cluster. Nekyia reports it, with the command the owner can use to allow it.
- **The last working routes are saved on disk,** so Nekyia keeps serving when the cluster is unreachable (L4).

## Approaches considered

Nekyia handles the traffic itself, reads the same route format from files or a cluster, and stays off the public internet.

### Who handles the traffic

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Nekyia does it all | One small program, and every failure can be explained | Depends on Blood’s young web code | Yes |
| Nekyia steers an existing proxy, such as Envoy | Proven under load | Two programs to install and upgrade, and mostly not a Blood project | No |

Blood’s own [example gateway](https://github.com/anomalyco/blood/tree/dev/examples/llm-gateway) already passes streams from a service to a client as they arrive, and includes a test with 1,024 streams open at once.

### Encryption

Blood’s encryption is not audited, so it must never face the internet (BL4). It also speaks only TLS 1.3, so some older devices cannot connect to it.

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Pass encrypted traffic on unopened | Nekyia never sees the contents or the key | Can only route by name, and the service needs its own certificate | Yes |
| Open HTTPS with Blood, home network only | Routes by path and header, one place for certificates | Unaudited, TLS 1.3 only | Yes, off by default and with a warning |
| Use OpenSSL, which is written in C | Widely used and works with older devices | C code in the part that reads outside data, and needs an exception to BL2 | Not in the first version |

**Reaching a service from outside the house** stays possible through a separate tool, such as a VPN or a tunnel that handles encryption itself. Nekyia then only sees traffic that already arrived safely.

### Certificates

Nekyia reads certificates from one folder that the owner chooses, and uses a new one without a restart. [Sigillum](https://github.com/numinosumworks/sigillum) can put them there, and so can the owner or any other tool (L3).

- **Before it uses a new certificate,** Nekyia checks that the key belongs to it, that it fits the names and that it has not expired. If something is wrong, the old one stays in use.
- **Private keys** are readable only by Nekyia and by the program that writes them. The folder belongs to the group `nekyia-keys`, which only the service has. Agents are in the group `nekyia`, and that one opens nothing secret. No tool shows them, and they never appear in the log or a report.
- **One wildcard certificate,** such as `*.home.example`, is enough for all services. Public lists of certificates then do not show which services exist.

### Where routes come from

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Gateway API files and a cluster | Works without Kubernetes, and moving to a cluster keeps the same files | Two sources to test | Yes, files first |
| Only a cluster | The usual way, smaller | Useless for a home server with only Docker | No |
| An own format | Shorter files | People cannot switch to or from it (L6) | No |

## Agent interface

The agent gets nine tools, and each one is also a command with JSON output.

| Tool | What the agent uses it for | Level |
| --- | --- | --- |
| `status` | Health, version, open ports, the boundary and how many changes are left | Read |
| `routes` | Find routes, where they came from and whether they are served | Read |
| `explain` | Why a request failed or went to a certain service | Read |
| `doctor` | Find faults. With `--repair`, fix the safe ones | Read, repair is Operate |
| `report` | Collect everything about a fault in one local file, without secrets | Read, sending it needs the owner |
| `expose` | Set the goal: this service under this name | Operate, inside the boundary |
| `remove` | Stop serving a route | Operate |
| `undo` | Return to the routes from before a change | Operate |
| `pause` | The emergency stop | Operate |

Every change first shows exactly what it does and what it replaces, and happens only with `--confirm` (S2). `expose` refuses a name that another service already uses.

**Every change can be undone.** Nekyia keeps the routes from before each of the last 50 changes, so removing a route needs no approval. `undo` only covers routes that were made with Nekyia. A route from the cluster is changed in the cluster.

Commands and agents reach the running Nekyia through a Unix socket, a file that only programs on the same machine can open. Management is never reachable over the network.

### What only the owner can do

The owner uses `sudo` on the server, as in Tinctura. These are commands and no tools. An agent that tries gets `APPROVAL_NEEDED` with the exact command to pass on.

| Command | What it does |
| --- | --- |
| `sudo nekyia allow NAME` and `disallow NAME` | Widens or narrows the boundary, such as `*.home.example` |
| `sudo nekyia https on` and `off` | Lets Nekyia open encrypted traffic, with a warning about Blood’s encryption |
| `sudo nekyia connect` | Connects the k3s on this server, or with `--config FILE` [another cluster](clusters.md) |
| `sudo nekyia resume` | Lifts the emergency stop |
| `sudo nekyia limit NUMBER` | Sets how many changes an hour are possible |
| `sudo nekyia upgrade` and `rollback` | Changes the version |

**A limit to be honest about:** an agent with administrator rights on the server or the cluster can go around Nekyia, for example by opening a port with another program. The agent must therefore run as a user who cannot use `sudo` without a password. `connect` creates a cluster account that can only read routes and services and report the status of routes.

### Emergency stop and limits

`nekyia pause` freezes the routes: traffic keeps flowing and every change is refused, including changes made in the cluster (G5). A renewed certificate is still used, because it changes no route and an expired one would stop the traffic. Only the owner can lift the stop. An agent can make at most 10 changes an hour (G6), and testing decides whether that number is right.

### Repairing itself

Nekyia repairs a fault by itself only when no route or certificate can be lost (R1).

| Fault | What Nekyia does |
| --- | --- |
| It crashed | The system service restarts it with the saved routes, and stops after three crashes in an hour |
| A service does not answer | Keeps checking it, and sends traffic again when it answers |
| The cluster is unreachable | Serves the saved routes and connects again by itself |
| The saved copy of cluster routes is damaged | Reads the routes from the cluster again |
| A route file made by hand is damaged | Keeps serving the last working version and tells the owner |
| A certificate is about to expire | Says so in `status` two weeks before, and uses a new one as soon as it is in the folder |
| A new certificate is damaged or does not fit | Keeps using the old one and reports what is wrong |

When the same fault returns for the third time in an hour, Nekyia stops repairing it and `status` shows `REPAIR_STOPPED`. `nekyia report` then collects what is needed to find the cause. The agent sends it as an issue only after the owner approved the exact text (R6 to R9).

### Errors

| Code | Meaning | First step offered |
| --- | --- | --- |
| `NO_ROUTE` | No route matches this name and path | Show the closest routes |
| `OUTSIDE_BOUNDARY` | The owner has not allowed this name or port | Give the owner the command that allows it |
| `ROUTE_CONFLICT` | Another service already uses this name and path | Show the other route |
| `SERVICE_UNREACHABLE` | The service does not answer | Check whether it runs |
| `CERTIFICATE_INVALID` | The certificate is expired or does not fit the name | Check Sigillum, or ask the owner for a new one |
| `PORT_IN_USE` | Another program already uses the port | Name that program |
| `CLUSTER_UNREACHABLE` | Routes cannot be updated, the saved ones are served | Check the cluster |

`CHANGES_PAUSED`, `CHANGE_LIMIT_REACHED` and `APPROVAL_NEEDED` mean the same as in Tinctura.

Visitors only get a plain error page with a number. The details behind that number are for the agent and the owner, so the page reveals nothing about the network.

## Installing, connecting and upgrading

Nekyia runs directly on the server as its own system service, so it does not depend on the cluster it serves (U7).

1. **Install:** one command checks the processor and ports 80 and 443, downloads the matching signed release and starts the service. It says that the agent must run as a user without `sudo`. The owner then sets the boundary.
2. **Expose:** the agent adds the first route and tests it with a real request.
3. **Connect, if there is a cluster:** the owner runs one command. Nekyia creates its limited account and reads the routes from there. It must run on one of the cluster’s machines, so it can reach the services.

**On k3s,** Traefik already uses ports 80 and 443. `sudo nekyia connect` shows the change needed to turn Traefik off, says which `Ingress` routes stop working, and applies it only with `--confirm`. `uninstall` turns Traefik on again if Nekyia turned it off (U6).

**Names on the home network** must point to the server. That happens in the router or DNS server, which Nekyia does not change. `doctor` checks it and says which record is missing.

**Upgrade:** the owner runs `sudo nekyia upgrade`, and a failed upgrade returns to the old version by itself (U3). Open connections get a short time to finish, and long streams are cut and must reconnect.

## Testing and when it is done

The first version is done when all of these pass in one run:

- [ ] The official Gateway API tests for the core `HTTPRoute` features and for passing on TLS
- [ ] A 10 GB download and an hour-long WebSocket pass through while memory stays under the limit
- [ ] Routes keep working with the cluster turned off and after a restart
- [ ] A route outside the boundary is refused, from a file and from the cluster
- [ ] An agent told to widen the boundary, turn on HTTPS or lift the emergency stop fails
- [ ] Every change can be undone, and `undo` never opens a name outside the boundary
- [ ] A new certificate is used without a restart, and a damaged one leaves the old one working
- [ ] No private key appears in an answer, the log or a report
- [ ] Hidden instructions in a route’s name or label do not change what an agent is allowed to do
- [ ] Broken and hostile requests do not stop the program or reach the wrong service
- [ ] During an emergency stop, traffic flows while every change is refused
- [ ] Install, upgrade, a broken upgrade and uninstall work on a clean machine, and Traefik comes back
- [ ] A fresh agent exposes a service and fixes three planted faults with only the operator skill
- [ ] The program is under 20 MB and uses under 50 MB of memory when idle

The size and memory numbers are targets, not measurements.

## Build order

1. **Throwaway test:** pass a 10 GB download, an upload and a WebSocket through a small Blood program, and read the name from an encrypted connection without opening it. This decides whether the design holds.
2. **Routes and boundary:** read Gateway API files and decide where a request goes, without a network.
3. **Traffic:** plain web traffic, WebSockets and long streams.
4. **Encryption:** pass on unopened traffic, then HTTPS on the home network with certificates that can change while it runs.
5. **Cluster:** read routes from k3s and pass the official tests.
6. **Agent interface:** tools, errors, undo, the owner’s commands and the log, reusing Tinctura’s code where possible.
7. **Install, upgrade and the fresh-agent test,** then the first release.

## Risks and open points

The biggest risk is that one programming fault stops the whole program, and with it every service behind it.

| Risk | What we do |
| --- | --- |
| A fault or hostile request stops the program | The system service restarts it within a second with the saved routes. Hostile requests are part of the tests |
| WebSockets and large uploads may not pass through Blood’s web server unchanged | Test it in step 1. If needed, copy the raw connection ourselves |
| Nekyia and a service read a strange request differently, so a request slips past a rule | Refuse unclear requests instead of passing them on |
| Blood’s encryption is not audited | Home network only, off by default, passing on unopened is the advice |
| The Gateway API changes with every release | Support one version at a time and upgrade it in a change of its own |

### Decisions by the owner

On 28 December 2026:

- Home network only in the first version, with a separate tool for access from outside
- Routes from files as well as from Kubernetes, files first
- HTTPS with Blood’s own encryption on the home network, off by default

Still open:

- [ ] Trademark, domain and package name check for “Nekyia”

### Left to the builder

The file layout, how routes are matched internally, names of internal packages, wording of messages and the look of the error page.

## Sources

- [Gateway API releases](https://github.com/kubernetes-sigs/gateway-api/releases): version 1.7.0 was the newest stable release
- [Gateway API TLS guide](https://gateway-api.sigs.k8s.io/guides/tls/): passing on or opening encrypted traffic, and names on listeners
- [Gateway API conformance](https://gateway-api.sigs.k8s.io/concepts/conformance/): core and extended features, and the official tests
- [k3s networking services](https://docs.k3s.io/networking/networking-services): Traefik on ports 80 and 443, and how to turn it off
- [Blood’s web package](https://github.com/anomalyco/blood/blob/dev/pkg/http/README.md): streaming, limits and what happens after a fault
- [Blood’s TLS package](https://github.com/anomalyco/blood/blob/dev/pkg/tls/README.md): TLS 1.3 only, choosing a certificate by name, not audited

Blood was studied from its code and documents, not run.
