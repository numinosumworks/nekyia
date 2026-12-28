# 0005. Undo for agents, sudo for the owner

- **Status:** Accepted
- **Date:** 2026-12-28

## Context

An agent should work without asking for every step, but it must not open what the owner never allowed, or approve its own request (S4). Tinctura solved this with an undo ([its decision 0011](https://github.com/numinosumworks/tinctura/blob/main/docs/adr/0011-delete-with-an-undo.md)) and with `sudo` ([its decision 0012](https://github.com/numinosumworks/tinctura/blob/main/docs/adr/0012-the-owner-uses-sudo.md)).

## Decision

An agent may add and remove routes inside the boundary, and each of the last 50 changes can be undone. Only an administrator can change the boundary, turn on HTTPS, connect a cluster, lift the emergency stop, change the limit or upgrade.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Undo and `sudo` | No page and no code to keep safe, and the same way as in Tinctura | The owner needs a terminal on the server |
| A page where the owner approves requests | Works from a browser | A lot of code, and a manual step for each request |
| Let agents change the boundary | Nothing to do by hand | A confused agent could open anything. S4 forbids it |

## Consequences

- The agent must run as a user who cannot use `sudo` without a password. Nekyia cannot check that, so the installation says it.
- Commands and agents reach Nekyia through a Unix socket, never over the network.
- An undo never opens a name outside the present boundary.
