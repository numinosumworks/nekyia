# Progress of the first version

- **Started:** 2026-12-28 22:51 CET
- **Deadline:** 2026-12-29 07:51 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up | done |
| 1 | Throwaway test, results in `docs/proof.md` | done |
| 2 | Routes and boundary, without a network | busy: built, review missing |
| 3 | Traffic | busy: built, 10 GB and one hour running on GitHub, review missing |
| 4 | Encryption | busy: built, review missing |
| 5 | Agent interface | busy: built, review missing |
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
| [x] | Every change can be undone, and `undo` never opens a name outside the boundary | `blood test src/manage_tests.blood`, `python3 tools/agent-test.py target/nekyia` | Passed on the Mac, 2026-12-28 23:48 |
| [x] | A new certificate is used without a restart, a damaged one leaves the old one working | `python3 tools/traffic-test.py target/nekyia` | Passed on the Mac, 2026-12-28 23:34. Also with a wrong key, an expired one, and one without the old names |
| [ ] | No private key appears in an answer, the log or a report | | Not tested |
| [ ] | Hidden instructions in a route's name or label change nothing | | Not tested |
| [x] | Broken and hostile requests do not stop the program or reach the wrong service | `python3 tools/traffic-test.py target/nekyia` | Passed on the Mac, 2026-12-28 23:48 |
| [ ] | During an emergency stop, traffic flows while every change is refused | | Not tested |
| [ ] | Install, upgrade, a broken upgrade and uninstall on a clean machine, and Traefik comes back | | Not tested |
| [ ] | A fresh agent exposes a service and fixes three planted faults | | Not tested |
| [ ] | Under 20 MB, and under 50 MB of memory when idle | | Not tested |

## Choices

| Choice | Why |
|---|---|
| One thread carries all traffic and watches every connection, instead of one thread per connection as in Tinctura | Blood allows about 254 waiting threads. Browsers keep idle connections open, so a few devices, or one hostile one, could use them all |
| Bodies are copied by Nekyia itself, not by Blood's web server | Blood's web server keeps uploads in memory, and its `Spool` option is not finished |
| Nekyia reads the start of a request itself instead of with `http.next_head` | Blood's reader refuses methods it does not know, such as `PROPFIND`, which calendars and file servers need |
| Slow and large tests run on GitHub's machines | The owner's Mac was short of memory the whole evening |
| At most 1024 connections, with at most about 64 KB waiting in each buffer | Keeps memory limited. With 1024 visitors that all read slowly at the same time, it can still pass 50 MB |
| The address of the visitor is not sent to services, and what a visitor claims about it is removed | Blood does not report the address without C code, and services trust these headers |
| Parts of a route that Nekyia does not know make the route refused | Serving half of what a route says can open more than its author wanted |
| Only WebSocket may change the protocol of a connection | Nekyia could not read the requests after another change |
| The boundary is always the owner's own file, also with a cluster. Gateways in the cluster can only make it narrower | Otherwise anyone who can change the cluster could widen it |
| Routes from the cluster cannot point at Nekyia's own server or at a name outside the cluster | They would reach services that listen only for this server |
| When the traffic stops because of an error, the whole program stops | The system then starts it again. Running without traffic helps nobody |
| Private keys are not copied to the data folder | A copy is one more place to lose them. After a restart with a damaged certificate, its names have no HTTPS until it is repaired |
| No HTTPS on a server with a public IPv4 address of its own | The encryption must not face the internet (BL4). Nekyia cannot see a port that the router forwards |
| `expose` refuses a name that is only partly allowed, such as `*.example` when `*.home.example` is allowed | The owner decides about all of a name |
| `allow`, `disallow` and `https` show first what they do and need `--confirm`. `resume` and `limit` work at once | A preview shows the owner which traffic changes. The other two change no traffic |
| During the stop, the owner cannot use `allow` either, and must use `resume` first | The stop freezes every route, whoever asks |
| `doctor` names the user of a program that holds a port, not the program | Nekyia does not run as root, so the system does not tell it |
| Over HTTPS, the name in the request must be the name the encryption was made for, or the answer is 421 | One connection must not reach another name |

## Blocked

- **The throwaway program is still there** (`proof/` and `.github/workflows/proof.yml`): a safety hook on the Mac refused its removal, so it was not tried again. Nothing depends on it, and the owner can delete both.

## Next

1. Look at the `traffic` run on GitHub (10 GB and an hour-long WebSocket) and write its numbers into the list above.
2. Let a second agent review steps 2 to 5, and fix what is serious.
3. Go on with step 6, Kubernetes: `docs/plans/step-6-kubernetes.md`, not yet written.
