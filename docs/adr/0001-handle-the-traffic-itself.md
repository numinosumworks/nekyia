# 0001. Handle the traffic itself

- **Status:** Accepted
- **Date:** 2026-12-28

## Context

A gateway can pass requests on itself, or steer an existing proxy that does. An agent must be able to find out why a request failed (A3), and a product should be one program (L1).

## Decision

Nekyia passes all traffic on itself.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Nekyia does it all | One small program, and every failure can be explained | Depends on Blood's young web code |
| Steer an existing proxy, such as Envoy | Proven under load | Two programs to install and upgrade, and mostly not a Blood project |

## Consequences

- A throwaway test comes first: a 10 GB download, an upload, a WebSocket, and reading the name of an encrypted connection without opening it. If it fails, this decision is looked at again.
- A fault in Nekyia stops every service behind it, so it must restart within a second with its saved routes.
