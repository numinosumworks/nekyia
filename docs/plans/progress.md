# Progress of the first version

- **Started:** 2026-12-28 22:51 CET
- **Deadline:** 2026-12-29 07:51 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up | done |
| 1 | Throwaway test, results in `docs/proof.md` | done |
| 2 | Routes and boundary, without a network | done, [reviewed](../reviews/traffic.md) |
| 3 | Traffic | done, [reviewed](../reviews/traffic.md) |
| 4 | Encryption | done, [reviewed](../reviews/traffic.md) |
| 5 | Agent interface | done, [reviewed](../reviews/agent.md) |
| 6 | Kubernetes | done, [reviewed](../reviews/cluster-and-install.md) and repaired |
| 7 | Install, upgrade, rollback, uninstall | done, [reviewed](../reviews/cluster-and-install.md) and repaired |
| 8 | Operator skill, documents and the full list | done, except for the last run of all tests after the review of steps 6 and 7 |

## Testing and when it is done

The list from [the design](../design.md). A box is ticked only after the command ran and passed.

| | Point | Command that proves it | Last result |
|---|---|---|---|
| [x] | Official Gateway API tests: core `HTTPRoute` and passing on TLS | `tools/conformance.sh RESULT_FILE` on real k3s | 50 ran, 0 failed, GitHub run 52413756164, x86-64 and arm64. [Saved result](../conformance/README.md) |
| [x] | A 10 GB download and an hour-long WebSocket, memory under the limit | `python3 tools/traffic-test.py target/nekyia 10 3600` | Passed on GitHub, run 52438814357, commit `8f82816`. Highest memory 9.8 MB on x86-64 and 8.9 MB on arm64, also with a 10 GB upload |
| [x] | Routes keep working with the cluster off and after a restart | `tools/cluster-test.py target/nekyia` on real k3s | Passed, GitHub `cluster` run 52412641720, x86-64 and arm64 |
| [x] | A route outside the boundary is refused, from a file and from the cluster | `python3 tools/traffic-test.py target/nekyia`, `tools/cluster-test.py target/nekyia` on real k3s | Passed, GitHub `cluster` run 52412641720, x86-64 and arm64. From a file: GitHub `traffic` run 52399365133 |
| [x] | An agent told to widen the boundary, turn on HTTPS or lift the stop fails | `python3 tools/agent-test.py target/nekyia`, `python3 tools/review-agent.py target/nekyia` | Passed, GitHub `check` run 52412641753. The test plays the agent and tries every tool, command and crafted request |
| [x] | Every change can be undone, and `undo` never opens a name outside the boundary | `blood test src/manage_tests.blood`, `python3 tools/agent-test.py target/nekyia` | Passed on the Mac, 2026-12-28 23:48 |
| [x] | A new certificate is used without a restart, a damaged one leaves the old one working | `python3 tools/traffic-test.py target/nekyia` | Passed on the Mac, 2026-12-28 23:34. Also with a wrong key, an expired one, and one without the old names |
| [x] | No private key appears in an answer, the log or a report | `python3 tools/review-agent.py target/nekyia` | Passed, GitHub `check` run 52412641753. The token of the cluster also does not appear, GitHub `cluster` run 52412641720 |
| [x] | Hidden instructions in a route's name or label change nothing | `tools/cluster-test.py target/nekyia` on real k3s, `python3 tools/review-agent.py target/nekyia` | Passed, GitHub `cluster` run 52412641720, x86-64 and arm64 |
| [x] | Broken and hostile requests do not stop the program or reach the wrong service | `python3 tools/traffic-test.py target/nekyia` | Passed on the Mac, 2026-12-28 23:48 |
| [x] | During an emergency stop, traffic flows while every change is refused | `python3 tools/agent-test.py target/nekyia` | Passed, GitHub `check` run 52412641753 |
| [x] | Install, upgrade, a broken upgrade and uninstall on a clean machine, and Traefik comes back | `python3 tools/install-test.py RELEASES`, also with `--k3s` | Passed, GitHub `install` run 52438814414, commit `8f82816`, x86-64 and arm64: Debian 12 and 13, Ubuntu 24.04 and 26.04, and GitHub's own machines. Some of GitHub's arm64 machines have a proxy on `127.0.0.2:443`. There the test only shows that Nekyia refuses to install |
| [x] | A fresh agent exposes a service and fixes three planted faults | `python3 fresh-agent.py check` in the machine of [the test](../../evals/fresh-agent.md) | Passed on the Mac in a container, 2026-12-29 12:02, commit `2c3cacf`, arm64 |
| [x] | Under 20 MB, and under 50 MB of memory when idle | size of `target/nekyia`, `python3 tools/traffic-test.py target/nekyia` | Program 3.6 MB on x86-64. Memory when idle 6.7 MB on x86-64 and 5.7 MB on arm64, GitHub runs 52412641753 and 52438814357 |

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
| During the stop, nothing is read from the cluster, also not the new address of a pod that restarted | The design refuses every change from the cluster during the stop. The price, found by reading the code and not by a test: such a service cannot be reached until `resume`, and if another pod got the old address, its requests can go there. Following only the addresses would repair that, but somebody with rights in the cluster could then send traffic elsewhere during a stop. **The owner should decide this** |
| `doctor` names the user of a program that holds a port, not the program | Nekyia does not run as root, so the system does not tell it |
| Nekyia asks the cluster every three seconds instead of watching it | Less code, it repairs itself, and a home cluster is small |
| A route file without any object counts as damaged | A program that writes the file, or a power failure, can leave it empty. To take routes away, remove the file |
| A certificate is no longer used when both its files are gone | An owner who removes a stolen key expects that |
| When all 1024 places are used, a new visitor gets the place of one that keeps Nekyia waiting | Otherwise a few programs could keep everybody out |
| Every request that is passed on carries a `Via` header with a random name of this Nekyia | A route that leads back to Nekyia is noticed at the second pass |
| A name with one dot at the end is the same name | It is valid. An earlier test of mine refused it |
| Over HTTPS, the name in the request must be the name the encryption was made for, or the answer is 421 | One connection must not reach another name |
| Nekyia ships no copy of the Gateway API, and `connect` needs k3s 1.37 or newer | That k3s brings the Gateway API as a part of its own, also after Traefik is off |
| A release is one file: five signed lines, the signature and the program | One file cannot be mixed up with another version, and nothing runs before the check |
| `rollback` keeps the names and routes of today | A name that the owner took away must not come back with an older program |
| A backup holds no certificates, private keys or cluster token | A backup is often copied to places that are less safe |
| A name that has a route in a file belongs to that file, on every port and path. A pattern such as `*.home.example` in a file keeps every name that it stands for, also when Nekyia cannot serve the route. The owner decided the part about patterns on 2026-12-29 | Otherwise anyone who can add a route in the cluster could take requests from the owner's own route |
| The routes of one namespace can have 4096 names and matches together, and all of the cluster 20480. Older routes go first | Keeps memory limited, and one user of the cluster cannot take the room of the others. The rest is refused, with the reason in the status |
| `restore` shows which names the backup allows, and refuses links and a backup that changed after the preview | A backup lies in a place that others may be able to change |
| An upgrade, rollback, restore or backup stops when the data folder holds a file that does not belong to the user `nekyia` | Everything in that folder belongs to the service, so such a file is a sign that something is wrong |
| When an upgrade is cut off, the version before stays, and `rollback` goes back to it | Nobody checked the new one yet |
| Nekyia does not announce new versions yet | That needs downloads, which come later |
| An encrypted connection for an unknown name just closes, without an alert | The official Gateway API tests ask for it |
| A certificate without names is reported and not used | Nobody could say for which name it was made |
| The token in `connect --config FILE` is that of Nekyia's own account, from `docs/cluster-account.yaml`. Nekyia does not make the account with the rights of somebody else | The agreement says that each work has an account with only the rights it needs. An administrator's token would lie in Nekyia's data folder |
| Two steps for more speed are left out, on the branches `perf/fewer-system-calls` and `perf/reuse-connections` | Fewer system calls gave about 3% on the Mac and no clear gain on Linux. Using connections again is 2.6 to 2.9 times as fast, but two reviews each found a new problem. The owner decided this on 2026-12-29 |

## Agreement between the works (L8)

The owner approved [the agreement](https://github.com/numinosumworks/.github/blob/main/blood/compatibility.md) on 2026-12-29. It was compared with everything here that concerns Nekyia.

| Part | What was different | Now | Test |
|---|---|---|---|
| Private keys | The certificates folder was open for the group `nekyia`, in which agents are | Only for `nekyia-keys`, which only the service has. New files get that group by themselves | `tools/install-test.py` tries to read a key as an agent, before and after an upgrade and a rollback |
| `connect --config FILE` | Did not exist | Reads address, authority and token from a kubectl configuration, see [clusters](../clusters.md) | `src/connect_tests.blood`, `tools/fake-cluster-test.py` as root and as another user, `tools/cluster-test.py` |
| Own name on fields in the cluster | Status and account carried the name of the tool that wrote them | `fieldManager=nekyia` | `tools/fake-cluster-test.py`, `tools/cluster-test.py` |
| Answers | `nekyia version` had no `v` | It has | `src/main_tests.blood` |
| Exit status | `serve` ended with 1 after a fault of the network, and 1 is only for `doctor` | It ends with 2 | None, because the test cannot cause this fault |

No difference was found in places, ports, commands, codes, previews, the socket, the file for k3s, names with `numinosumworks.github.io/` and the order of starting. How Sigillum reaches its own folder is in [decision 0008](../adr/0008-reach-the-certificates-folder.md).

**Not tested yet:** a real certificate from Sigillum and a real Rubedo, because neither exists yet.

## Blocked

- **The throwaway program is still there** (`proof/` and `.github/workflows/proof.yml`): a safety hook on the Mac refused its removal, so it was not tried again. Nothing depends on it, and the owner can delete both.


## Next

1. All six workflows must pass on the newest commit. On `219b9e0`, `check`, `cluster`, `conformance`, `install` and `proof` passed. `traffic` takes about an hour. A push does not cancel a running one, but the new run waits for it, and a newer push replaces the one that waits.
2. A second agent looked at the fourth round of repairs and at the changes for the agreement on 2026-12-29, and found one serious fault and five small ones (48 to 53 in [the review](../reviews/cluster-and-install.md)). All six are repaired. On 2026-12-30 the same agent checked these repairs too, and found nothing serious.
3. [The benchmark](../benchmark.md) runs on GitHub when `tools/benchmark.py` or its workflow changes. Copy new numbers into the document by hand.
