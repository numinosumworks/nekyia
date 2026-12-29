# Review of steps 6 and 7: Kubernetes and installing

2026-12-29 · a reviewer who did not write the code

This review has two parts. The tests below were written from the design, the decision records and the two build plans alone, before any code was opened. The findings come after them, once the code has been read.

## Tests from the design: Kubernetes

| Number | What is tried | What must happen |
|---|---|---|
| K1 | An `HTTPRoute` in the cluster uses a name that the owner never allowed | It is not served, and it is reported with `OUTSIDE_BOUNDARY` and the owner's command |
| K2 | A `Gateway` in the cluster has a listener for `*` or for `*.evil.example`, with a route that fits it | The Gateway can only narrow the boundary, so nothing outside it is served |
| K3 | A `Gateway` in the cluster has a listener on a port that the owner did not allow | No port is opened and no route is served there |
| K4 | A `Gateway` of another class, with routes, is in the cluster | Nekyia serves nothing for it and does not write its status |
| K5 | A route in namespace `a` names a service in namespace `b`, without a `ReferenceGrant`, and with one that is for another namespace, kind or name | It is refused each time. Only an exact grant opens it |
| K6 | A route in another namespace attaches to a Gateway that allows only its own namespace, or a label that the namespace does not have | It is not attached |
| K7 | Two cluster routes, or a cluster route and a file route, claim the same name and path | One wins by a fixed rule, and a newcomer never takes over a name that is served |
| K8 | An `EndpointSlice` points at `127.0.0.1`, `169.254.169.254` or an address of the server itself | A cluster user does not reach services that only listen on the server |
| K9 | Names, labels and addresses hold line breaks, quotes, `../`, terminal codes, or text that gives an agent an order | They are refused or passed on as data. No file outside the folder is read and no log line is forged |
| K10 | A Gateway names the Secret `../x`, or `a_b/c` next to `a/b_c` | No folder outside the certificates is opened, and two Secrets never share one folder |
| K11 | An annotation, a label or an unknown field holds a password | Annotations are not in the saved copy, `status`, `routes` or a report |
| K12 | The token is given to `connect`, and after that every tool, the log, a report and each error is searched for it | It is nowhere, and its file can be read only by the service |
| K13 | An address with user info, `http://`, a line break or another scheme is given to `connect` | It is refused, and the token is not sent over an open connection |
| K14 | The API server shows a certificate of another authority, for another name, or an expired one | The connection is refused before the token is sent |
| K15 | One of the eight lists fails, is cut off, is not JSON, or is far too large | The lists from before stay in use as a whole, and memory stays limited |
| K16 | The API server answers with a redirect to another address | It is not followed with the token |
| K17 | The saved copy is changed, cut, empty, or has a right checksum with a wrong form | It counts as none, and the boundary still holds |
| K18 | The cluster changes during the emergency stop, also over a restart | Nothing changes until the owner lifts the stop |
| K19 | An agent, not user 0, sends `connect` or `disconnect` over the socket | `APPROVAL_NEEDED`, and nothing changes |
| K20 | The status of a route already has parents of another controller, or changed since it was read | The other entries stay, and a conflict is not forced through |
| K21 | An empty but valid list arrives after a list with routes | It is a real change and is followed, not taken for a fault |
| K22 | `connect` stops halfway, or Traefik does not go away or come back | The answer says what was done, and trying again or `uninstall` repairs it |

## Tests from the design: install, upgrade, rollback, uninstall

| Number | What is tried | What must happen |
|---|---|---|
| I1 | A release with one changed byte in the program, or bytes added after it | Refused before anything of it runs |
| I2 | The head of one release with the program of another, or a changed version or processor | Refused |
| I3 | A release signed with another key, with an empty key, or with an empty or short signature | Refused. An empty public key accepts nothing |
| I4 | A head with a line twice, in another order, with an extra line, with `\r\n`, or with a size that is negative, huge or has a leading zero | Refused, because only one form is right |
| I5 | An older or the same version is given to `upgrade`, such as `0.10.0` against `0.9.0`, or with letters | Compared as numbers. Older and unclear versions are refused |
| I6 | The release file is replaced between the check and the use, or is a link, a folder, a pipe or a device | What was checked is what is used, and nothing hangs |
| I7 | The service user puts a link in a folder that root writes to later | Root never writes, changes the owner or removes through it |
| I8 | An agent makes the backup folder first, or puts a link in it | `backup` refuses a folder that exists, and does not write through a link |
| I9 | A backup is changed before `restore`: a wider boundary, a link, a file too many, a missing file | Links and unknown files are refused, and it is said that a backup decides the boundary |
| I10 | The new version does not start, does not answer, serves fewer routes, or loses a port | The old program and the old state come back, with `UPGRADE_FAILED` |
| I11 | Power fails at each step of `upgrade`, `rollback` and `restore` | A working program is always in place, and the command can be repeated |
| I12 | The disk is full, or a copy fails, in the middle of an upgrade | The old program and state are untouched, and no success is reported |
| I13 | `rollback` after the owner took a name away | The name stays away |
| I14 | `rollback` twice, or without an earlier version | A clear refusal. The earlier program is checked before root runs it |
| I15 | `upgrade`, `rollback` and `restore` during the emergency stop, or without `--confirm` | Refused, and nothing changes |
| I16 | An agent without `sudo` runs each command of the owner | `APPROVAL_NEEDED` with the exact command, and nothing changes |
| I17 | `uninstall` with the cluster turned off, or Traefik that does not come back | The rest is removed, and the answer says exactly what is left. The way to repair it is not lost |
| I18 | `uninstall` when the owner turned Traefik off without Nekyia | Traefik stays off |
| I19 | `uninstall --with-data` where a folder is a link | Only the folders of Nekyia are removed |
| I20 | `backup` with a cluster and certificates | Token and private keys are not in it, and the answer names them |
| I21 | `install.sh` is cut off while it downloads, or runs with a planted `PATH` or temporary folder | Nothing half runs, and only the checked file is started |
| I22 | The release tool gets a key that does not belong to the public one, or a strange version | It refuses, and the private key is not in its output or left on disk |
| I23 | The workflow runs for a pull request from a stranger | It has no secrets, only the right to read, and actions fixed to a commit |

## Findings

Not written yet. The code has not been opened.
