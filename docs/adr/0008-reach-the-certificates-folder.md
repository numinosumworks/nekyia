# 0008. Let other programs reach only their own certificates folder

- **Status:** Proposed
- **Date:** 2026-12-29

## Context

[The agreement between the works](https://github.com/numinosumworks/.github/blob/docs/works-together/blood/compatibility.md) says two things. Only the service of Nekyia is in the group `nekyia-keys`, which can open `/etc/nekyia/certificates`. And Sigillum writes in its own folder inside it, `sigillum-NUMBER`.

Sigillum runs as its own user, so it cannot pass through the outer folder. A test on Debian 13 showed this: writing to a `sigillum-1` that belongs to the user `sigillum` ended with `Permission denied`.

## Decision

The folder of Nekyia stays closed. The installation of Sigillum, which runs as root, makes `sigillum-NUMBER` with the owner `sigillum`, the group `nekyia-keys` and the mode `2750`. The unit of Sigillum then gets only this folder, under another path: `BindPaths=/etc/nekyia/certificates/sigillum-NUMBER:/run/sigillum/nekyia`.

On Debian 13, the user `sigillum` could then write a key with the mode `0640`. The service of Nekyia could read it, a user of the group `nekyia` could not, and Sigillum could not list the other certificates.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Bind the folder into the unit of Sigillum | Nobody gets more rights | Every program that writes certificates needs a line in its unit |
| Let everybody pass through the outer folder (`2751`) | Works without systemd | A key that the owner copied with the mode `0644` can be read by an agent who guesses its name |
| Put Sigillum in the group `nekyia-keys` | Simple | Sigillum can read the keys of the owner, and the agreement forbids it |

## Consequences

- Nekyia needs no change for this. Sigillum has to follow it, so the owner decides for both.
- When Nekyia is not installed, the folder is missing and the line in the unit must be left out.
