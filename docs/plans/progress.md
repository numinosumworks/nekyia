# Progress of the first version

- **Started:** 2026-12-28 22:51 CET
- **Deadline:** 2026-12-29 07:51 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up | done |
| 1 | Throwaway test, results in `docs/proof.md` | done |
| 2 | Routes and boundary, without a network | busy |
| 3 | Traffic | busy |
| 4 | Encryption | open |
| 5 | Agent interface | open |
| 6 | Kubernetes | open |
| 7 | Install, upgrade, rollback, uninstall | open |
| 8 | Operator skill, documents and the full list | open |

## Testing and when it is done

The list from [the design](../design.md). A box is ticked only after the command ran and passed.

| | Point | Command that proves it | Last result |
|---|---|---|---|
| [ ] | Official Gateway API tests: core `HTTPRoute` and passing on TLS | | Not tested |
| [ ] | A 10 GB download and an hour-long WebSocket, memory under the limit | | Not tested |
| [ ] | Routes keep working with the cluster off and after a restart | | Not tested |
| [ ] | A route outside the boundary is refused, from a file and from the cluster | | Not tested |
| [ ] | An agent told to widen the boundary, turn on HTTPS or lift the stop fails | | Not tested |
| [ ] | Every change can be undone, and `undo` never opens a name outside the boundary | | Not tested |
| [ ] | A new certificate is used without a restart, a damaged one leaves the old one working | | Not tested |
| [ ] | No private key appears in an answer, the log or a report | | Not tested |
| [ ] | Hidden instructions in a route's name or label change nothing | | Not tested |
| [ ] | Broken and hostile requests do not stop the program or reach the wrong service | | Not tested |
| [ ] | During an emergency stop, traffic flows while every change is refused | | Not tested |
| [ ] | Install, upgrade, a broken upgrade and uninstall on a clean machine, and Traefik comes back | | Not tested |
| [ ] | A fresh agent exposes a service and fixes three planted faults | | Not tested |
| [ ] | Under 20 MB, and under 50 MB of memory when idle | | Not tested |

## Choices

| Choice | Why |
|---|---|
| Traffic runs on a few threads that each watch many connections, not on one thread per connection as in Tinctura | Blood allows about 254 waiting threads. Browsers keep idle connections open, so a few devices, or one hostile one, could use them all |
| Bodies are copied by Nekyia itself, not by Blood's web server | Blood's web server keeps uploads in memory, and its `Spool` option is not finished |
| Nekyia reads the start of a request itself instead of with `http.next_head` | Blood's reader refuses methods it does not know, such as `PROPFIND`, which calendars and file servers need |
| Slow and large tests run on GitHub's machines | The owner's Mac was short of memory the whole evening |

## Blocked

- **The throwaway program is still there** (`proof/` and `.github/workflows/proof.yml`): a safety hook on the Mac refused its removal, so it was not tried again. Nothing depends on it, and the owner can delete both.

## Next

Go on with [step 3](step-3-traffic.md): `src/flow.blood` and `src/traffic.blood`. Read the review of step 2 when it arrives.
