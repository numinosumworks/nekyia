# Roadmap

What Nekyia can do, what comes next and what stays out. The order can change, and there are no dates. A step marked "Decision" starts only after the owner has decided it.

## What it can do now

| Area | Features |
|---|---|
| Routes | By name, path, header and method. Several services for one route, by weight. Redirects, and changes to headers |
| Traffic | HTTP/1.1, WebSockets, long streams and large files. Passing encrypted connections on unopened |
| HTTPS | TLS 1.3 with certificates from a folder, and a new one without a restart. Off by default |
| Sources | Gateway API files, k3s on the same server, or another cluster |
| Safety | Only names that the owner allowed, a preview before a change, `undo`, an emergency stop, and a limit on changes by agents |
| Agents | Nine tools, as commands with `--json` and over MCP |
| Finding faults | `explain`, `doctor` and `report` |
| System | Install, signed upgrades, rollback, backup, restore and uninstall on Debian and Ubuntu, x86-64 and arm64 |

## 0.1.0: the first release

The features are finished. These steps are for the owner:

- [ ] Check that the name Nekyia is free
- [x] Make the signing key, and put its public half in `src/release.blood` and `install.sh`
- [x] Leave one limit for later: Nekyia does not learn new addresses of pods during an emergency stop, so a service whose pod restarts can fail until `sudo nekyia resume`
- [ ] Delete the throwaway program: `proof/` and `.github/workflows/proof.yml`
- [ ] Publish

## Next: more apps work

| | Feature | Why | Decision |
|---|---|---|---|
| 1 | HTTPS from Nekyia to a service | Apps such as Proxmox answer only over HTTPS. Now they work only when passed on unopened | How to trust the certificate that such an app made itself |
| 2 | Change the path or name before a request goes to a service (`URLRewrite`) | Some apps expect to be at `/` | |
| 3 | Time limits for each route (`timeouts`) | Slow apps need more time, and others should fail fast | |
| 4 | Test with a real certificate from Sigillum and a real Rubedo | Neither existed when Nekyia was built | |

## After that: more comfort

| | Feature | Why | Decision |
|---|---|---|---|
| 5 | Ask a login service, such as Authelia, before a visitor may enter | One login for all apps | Yes: the design leaves sign-in out. Nekyia would only ask, and have no accounts or login page itself |
| 6 | HTTP/2 for visitors | Pages with many small files can load faster | |
| 7 | Announce new versions | The owner now has to look for them | Yes: Nekyia would then ask a server on the internet |
| 8 | A terminal interface like the one of Tinctura | See routes and faults at a glance | |
| 9 | Use connections to services again | 2.6 to 2.9 times as many requests in earlier tests. Built on the branch `perf/reuse-connections` | Yes: left out on 2026-12-29, because two reviews each found a new problem. It needs a repair and another review |

## Maybe, when somebody needs it

- Try again when a service fails (`retry`), and keep a visitor at the same service (`sessionPersistence`)
- Compression, and a limit on requests for each visitor
- Finding Docker containers without a route file
- More than one processor. Nekyia uses one, and that is [enough for a home](benchmark.md)
- TLS 1.2 for older devices, and HTTP/3. Both depend on what Blood offers

## Not planned

These are left out on purpose. The [design](design.md) and the [decisions](adr/README.md) say why.

- Direct use on the public internet, as long as Blood's encryption is not audited
- Requesting certificates, which is the work of Sigillum
- Own user accounts and login pages
- Raw TCP and UDP
- Attack filtering, such as a web application firewall
- Traffic between services inside a cluster
- Running on Windows or macOS
