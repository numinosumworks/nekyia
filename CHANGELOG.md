# Changelog

What changed in each release, for the people and agents who use Nekyia. Versions follow [Semantic Versioning](https://semver.org/).

## 0.1.0 (not released yet)

The first version. For home networks only: Nekyia must not face the internet.

- **Routes:** sends web traffic to services by name, path and header, with WebSockets and long streams. It can also pass encrypted connections on unopened.
- **Sources:** reads Gateway API files, and k3s 1.37 or newer on the same server, or another cluster with `sudo nekyia connect --config FILE`. The last working routes stay in use when the cluster is away. A name with a route in a file belongs to that file, also when the file has only a pattern for it, and the cluster cannot take it.
- **The boundary:** serves only names that the owner allowed with `sudo nekyia allow`, whatever the source of the route.
- **For agents:** nine tools, as commands with `--json` and over MCP with `nekyia mcp`. Changes show a preview first and can be undone. An agent can make 10 changes an hour, unless the owner sets another number.
- **Emergency stop:** `nekyia pause` stops every change while traffic continues. Only the owner can lift it.
- **HTTPS:** off by default. Uses certificates from a folder, and a new one without a restart. Only TLS 1.3, and the encryption is not audited. Only the group `nekyia-keys` can read the private keys, and agents are not in it.
- **Finding faults:** `explain`, `doctor` and `report`, with a fixed code and a next step for each fault.
- **System service:** install, upgrade, rollback, backup, restore and uninstall on Debian 12 and 13 and Ubuntu 24.04 and 26.04, on x86-64 and arm64. An upgrade that is not healthy goes back by itself.

### Known limits

- During an emergency stop, Nekyia does not learn the new address of a pod that restarts. That service can fail until the owner runs `sudo nekyia resume`.
- With 1024 visitors that all read slowly, memory can pass 50 MB.
