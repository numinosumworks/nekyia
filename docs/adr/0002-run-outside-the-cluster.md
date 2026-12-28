# 0002. Run outside the cluster it serves

- **Status:** Accepted
- **Date:** 2026-12-28

## Context

Nekyia also serves homes without Kubernetes, and must not depend on the cluster it serves (U7).

## Decision

Nekyia runs directly on the server as its own system service.

## Options considered

| Option | Good | Bad |
|---|---|---|
| System service | Works without Kubernetes, and keeps serving when the cluster is down | Needs its own installer, and must run on one of the cluster's machines to reach the services |
| Inside the cluster | The usual way to install a gateway there | Useless without Kubernetes, and gone when the cluster is down |

## Consequences

- The last working routes are saved on disk, so Nekyia keeps serving when the cluster is unreachable (L4).
- On k3s, Traefik must give up ports 80 and 443. Only the owner can do that, and uninstalling Nekyia turns it on again.
