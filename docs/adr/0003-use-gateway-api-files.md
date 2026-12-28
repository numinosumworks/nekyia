# 0003. Read Gateway API files, with or without a cluster

- **Status:** Accepted
- **Date:** 2026-12-28

## Context

Routes must be easy to move to or from another product (L6). Many homelabs use only Docker, and some use Kubernetes.

## Decision

Routes use the format of the Kubernetes Gateway API. Nekyia reads them from files first, and from a cluster as an option.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Gateway API files and a cluster | Works without Kubernetes, and moving to a cluster keeps the same files | Two sources to test |
| Only a cluster | The usual way, and smaller | Useless for a server with only Docker |
| An own format | Shorter files | People cannot switch to or from it |

## Consequences

- Every route passes the owner's boundary, whatever its source.
- `undo` covers only routes that were made with Nekyia. If it changed routes in the cluster, two programs could keep reversing each other.
- The Gateway API changes with every release, so Nekyia supports one version at a time.
