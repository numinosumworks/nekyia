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

## What happened with the findings

Written by the author of the code on 2026-12-29, after the review. The reviewer then checked these repairs, see [the second look](#second-look-at-the-repairs).

- **Repaired:** 1 to 11, 16, 18, 19, and of the private ones the status and the backups. After a failed `restore`, Nekyia now checks that it is well again (a part of 12). All tests of the review pass, also the private ones, and `src/install_tests.blood` has new ones.
- **Not changed:** the rest of 12, and 13, 14, 15, 17, and the private points about the size of lists, the folder of a backup and the addresses of services. They lose no routes and open no names. The owner can decide about them.

## What happened after the third look

Written by the author of the code on 2026-12-29. The reviewer then checked these repairs too, see [the fourth look](#fourth-look).

- **Repaired:** 34a to 34c, 35 to 41 and 43. All 12 tests of the third look pass, and so do its 3 private ones.
- **How 35 to 37 are repaired:** the file that marks a change that did not end now holds the name of the good copy. It stays until the names are in use again, and `doctor`, the previews and the answers show the exact folder.
- **3, not changed:** a `disallow` during the check of a new version is still undone when that version fails, and the answer says so.
- **42, not changed:** the limit of all namespaces stays five times that of one.

The text below is from the reviewer and describes the code before these repairs.

## Third look

2026-12-29 · by the reviewer, who did not write the repairs

This looks at commits 2ce1933 and ea550a8. `src/review_install_tests.blood` and `src/review_repairs_tests.blood` are the same as in 981a54b: no test was changed or removed. All 21 and all 15 pass, and so do the 12 tests of the author and the 13 private ones that should. `src/review_repairs_2_tests.blood` has 12 new tests, of which 4 pass and 8 fail. The failing ones stay until the faults are repaired, so `tools/check.sh` fails until then.

The author changed three places in older tests of `src/install_tests.blood`. The names of a pattern follow the decision of the owner. The limit in the test for many routes is now the one of a namespace, which follows from 20b. The test for a cut-off upgrade now calls `save_state` first, as the program does. Nothing else was loosened.

The tests use files in memory and a fake for the system programs. "Seen" means that a test showed it, "read" that nothing was run. Run them with `blood test src/review_repairs_2_tests.blood -k "third: "`.

### Verdict for each finding

| Finding | Verdict | How it was checked |
|---|---|---|
| 3 | Partly, as the author says. A `disallow` during the check is still undone, but the answer now says so. After a power failure and a `restore` of the copy, nothing says it | Read |
| 4 | Repaired. It brings the small fault 39 | Seen |
| 20a | Repaired. Root takes nothing from the folder of the service there any more. The same kind of fault is in another place, see 34c | Seen |
| 20b | Repaired for one namespace. Five namespaces can still fill the room of all, see 42 | Seen, the last point read |
| 20c | Repaired. Something else beside the table has no limit, see 34b | Seen |
| 20d | Repaired as the owner decided, with one gap, see 34a | Seen |
| 21 | Repaired. A move is used, and the service starts whatever else fails | Seen |
| 22 | Partly. `doctor` and the previews say where the copy is, but see 35 to 38 | Seen |
| 23, 24, 25 | Repaired. For 24, `status` and `doctor` still say nothing, see 40 | Seen |
| 26 to 31 | Repaired | Seen |
| 32 | Decided by the owner, and the code does it | Seen |
| 33 | Not changed, as the author says. The preview does show what the cluster loses, also for a pattern | Seen |

### Serious

**34a. and 34b.** These have a way to use them, so their details are only in the private file:

- 34a: The rule for who owns a name does not hold for every route in a file (`src/table.blood:90`, seen).
- 34b: What is kept about services has no limit (`src/table.blood:122`, was there before the repairs, seen, the memory is calculated).

**35. A second change makes Nekyia forget that the names are gone** (seen). A `restore` was cut off and the names are gone. The owner then runs `rollback` or `upgrade`. `save_state` moves the good copy to `/var/lib/nekyia-before-TIME` and copies the empty folder (`src/install.blood:163`). When this change ends, also when it fails, `end_change` removes `UNFINISHED`. From then on `doctor` is silent, and the answer says that Nekyia has "everything it knew before the change". `restore /var/lib/nekyia-before`, which the owner read earlier, now brings back the empty folder. Nothing is lost, and the preview did warn, but the exact name of the folder is never shown.
Test: "a second change that fails does not hide that the names of the first are gone".

### Small

- **34c.** When root removes the access to the cluster, one step needs another way. Details are private (`src/install.blood:474`, made worse by 2ce1933, seen, its command was run in a container).
- **36.** `CHANGE_CUT_OFF` can be shown although nothing was changed, and it stays until the next change that ends well. `restore` of Nekyia's own copy writes `UNFINISHED` before `save_state`. When `save_state` fails, for example on a full disk, nobody removes the file (new, seen). Test: "a restore that changed nothing does not count as cut off".
- **37.** `doctor` and the previews can name a copy that is not there. When `save_state` stops after it moved the old copy aside and before the new one is in its place, `/var/lib/nekyia-before` does not exist, and the good copy has a name with a time (`src/install.blood:163`, new, seen). Test: "the copy that doctor and the previews name is there".
- **38.** The advice `sudo nekyia restore /var/lib/nekyia-before` is refused in two cases. In both, the copy is good and can only be put back by hand:
  - A route file is a link. Nekyia serves such files, and `cp -a` keeps the link in the copy (`src/install.blood:485` checks this for `backup`, `save_state` does not, new, seen). Test: "Nekyia can restore its own copy when a route file is a link".
  - The copy has the number of a newer version. `rollback` is run by the newer version, so when it is cut off after the swap, the older one refuses the copy and says "upgrade Nekyia first" (`src/install.blood:553`, new, seen with a copy made by hand). Test: "after a rollback that was cut off, the version before can restore the copy".
- **39.** `uninstall` never ends when it could not start k3s and k3s is removed afterwards. The new file `/var/lib/nekyia-traefik` stays, so each run tries k3s again and fails with "k3s cannot be started again". Before, the file that counted was in the folder of k3s and went away with it. The answer does not name the new file (`src/install.blood:413`, new, seen). Test: "uninstall ends when k3s is gone, or says what is in its way".
- **40.** `status` says nothing when only a part of a cluster route is served, for example after the owner added a file with one of its names. `routes` and the state in the cluster do say it. The log has a line "route served" without a reason (`src/look.blood:103`, seen, the log read). Test: "status tells that a part of a route is not served".
- **41.** `backup` after a cut-off saves the empty folder and says that names and routes are saved, without a word about the copy (seen). Test: "a backup of a home that lost its names says so".
- **42.** The limit for all namespaces is 20,480 entries, five times the limit of one. Who can write in five namespaces with old routes can still keep out newer ones. The table can also be five times as large as before, and each request goes through it twice (read, the cost was not measured).
- **43.** `UNCHECKED` and `UNFINISHED` can come from two different changes: an upgrade that misses only its last step, and then a `restore` that is cut off. The healthy version then counts as unchecked, as in 27 (`src/install.blood:224`, read).

### Checked and found good

By a test that passes:

- `rollback`, `restore` of a backup and `restore` of Nekyia's own copy were stopped after each of their system commands, 38, 44 and 45 of them. Each time the names were in use, or in the copy that Nekyia names, and that copy could be previewed for a `restore`.
- A file that the owner adds by hand takes its names from the cluster, and `status` and the log say so. When it is removed, the cluster has them again.
- A name or pattern in a file also keeps out a `TLSRoute` of the cluster on port 443.
- `undo` shows when it takes a name from the cluster, for a name and for a pattern, also when the cluster uses only one path.

By reading only:

- `swap_in` moves only between folders in places of root, and moves the old folder back when the second move fails.
- The emergency stop that is kept after a failed change is written only into the copy of root.
- The time that decides which routes are older comes from the cluster, and a user of the cluster cannot choose it.

### Not checked

- Nothing was run with systemd, k3s, a real full disk or a real power failure. The fake stops the system commands, but files that Nekyia writes itself are still written after the stop. One small container was used for the command of 34c.
- Whether another program can change the folder of the service in a harmful way while `cp -a` copies it.
- How much memory and time a full table needs.
- `install.sh` and `tools/make-release.sh` were not run.

## What happened after the second look

Written by the author of the code on 2026-12-29. The reviewer then checked these repairs too, see [the third look](#third-look).

- **Repaired:** 4, 20a, 20b, 20c, 21 to 31. All 15 tests of the second look pass, and so do its private tests for 20b and 20c. The commands of 20a were repeated in a container and no longer do harm. `src/install_tests.blood` has new tests.
- **3, changed only in words:** a `disallow` during the check of a new version is still undone when that version fails. The answer now says that it must be done again.
- **22:** `doctor` and the next preview now say where the copy is, and `sudo nekyia restore /var/lib/nekyia-before` brings it back. Old copies are not removed by themselves while Nekyia stays installed.
- **20d and 32, decided by the owner:** a file keeps its names on every port, and a pattern in a file keeps every name that it stands for.
- **Not changed:** 33, and what the first list names.

The text below is from the reviewer and describes the code before these repairs.

## Second look at the repairs

2026-12-29 · by the reviewer, who did not write the repairs

This looks at commit fa6a8a6. The 21 tests of the review are the same as in 42028ce: none was changed or removed. They pass, and so do the 6 new tests of the author and the 10 private ones. `src/review_repairs_tests.blood` has 15 new tests, of which 4 pass and 11 fail. The failing ones stay until the faults are repaired, so `tools/check.sh` fails until then.

The tests use files in memory and a fake for the system programs, as before. "Seen" means that a test showed it, "read" that nothing was run. Run them with `blood test src/review_repairs_tests.blood -k "repairs: "`.

### Verdict for each finding

| Finding | Verdict | How it was checked |
|---|---|---|
| 1 | Repaired. One small gap is left, see 27 | Seen |
| 2 | Partly. The copy is safe now, but see 21 and 22 | Seen |
| 3 | Partly, and the repair brings a new fault, see 20a. A `pause` stays. A `disallow` that comes during the check is still undone, so the name opens again without a word | `pause` seen, `disallow` read |
| 4 | Partly. A failure is repaired. When `uninstall` is cut off after it removed the file and before k3s starts, the next one still says nothing about Traefik (`src/install.blood:375`) | Failure seen, cut-off seen in a trial that is not kept |
| 5 | Partly, details are private | Seen |
| 6 | Partly, and the repair brings a new fault, details are private | Seen |
| 7 | Repaired | Seen |
| 8 | Repaired. The preview names what is allowed, and a changed backup is refused. It does not say where the routes in the backup lead | Seen, the last point read |
| 9 | Partly, see 29 | Seen |
| 10, 11 | Repaired | Seen |
| 12 | Partly, as the author says | Read |
| 13, 14, 15, 17 | Not repaired, as the author says | Read |
| 16, 18, 19 | Repaired | Read |
| P1, P2 | Partly, the same as 5 and 6 | Seen |
| P3 to P6 | Repaired | Seen |
| P7, P8, P9 | Not repaired, as the author says | Read |

### Serious

**20a. to 20d.** These have a way to use them, so their details are only in the private file:

- 20a: How `put_state_back` keeps the emergency stop needs another way (`src/install.blood:180`, new, its commands were run in a container).
- 20b: How the limit of the table is shared needs a second look (`src/table.blood:149`, new, seen).
- 20c: Something beside the table still has no limit (`src/table.blood:141`, seen).
- 20d: Who owns a name when a file uses a pattern needs a decision of the owner (`src/decide.blood:22`, seen).

**21. On a full disk, a failed upgrade still leaves the home without a gateway** (seen). When the new version is not healthy, the service is stopped and the program before is copied back (`src/install.blood:205`). If that copy fails, nothing after it runs, and the service stays stopped. The answer does not say so. `UNCHECKED` is already on the same disk, so a move would need no space.
Test: "when the program before cannot be put back, the service is started all the same".

**22. After a change that was cut off, nobody hears that the names are gone** (seen). When the power fails between `rm` and `mv` in `restore` or `put_state_back` (`src/install.blood:182` and the same steps in `restore_state`), Nekyia starts with an empty folder. The good copy is in `/var/lib/nekyia-before`. `status` and `doctor` do not know about `UNFINISHED` (read). The next change moves the copy to another name without a word, and no command puts it back.
Test: "after a change that was cut off, the next one says where the names from before are".

### Small

- **23.** `expose` can end what the cluster serves without saying so. The cluster serves `*.home.example`, and somebody exposes `photos.home.example` with the path `/api`. All other paths of `photos.home.example` then answer 404, and the preview does not mention it (`src/expose.blood:195-199`, new, seen). Test: "the preview of expose says what the cluster no longer serves".
- **24.** A cluster route of which a file has one name, or of which some names are over the limit, gets the status "Nekyia serves this route" (`src/table.blood:145-151` and `src/state.blood`, new, seen). Test: "the cluster hears when only a part of a route is served".
- **25.** For a route over the limit, `status` gives the reason, but `explain` says "No route matches this name and path" and advises `expose` (`src/look.blood`, new, seen). Test: "explain says why a route over the limit is not served".
- **26.** The previews of changes leave out an HTTPS name of a file when the cluster passes a pattern around it on unopened, although visitors do get it (`hides_https` in `src/expose.blood:123` does not know the new rule, new, seen with a table made by hand). Test: "what the previews call served is what visitors get".
- **27.** When an upgrade succeeded and only its last `mv` is missing, the healthy version counts as unchecked. If the next upgrade fails, Nekyia goes back one version too far (`src/install.blood:212-214`, new, seen). Test: "a finished upgrade that was cut off at the last step counts as checked".
- **28.** A `restore` that fails turns the emergency stop on when the backup was made during one, although nobody asked for it now (`src/install.blood:180`, new, seen). Test: "a restore that fails does not turn the emergency stop on".
- **29.** `connect` still accepts `https://:6443`, `https://]`, `https://..`, two ports, and the port 99999 (`src/follow.blood:30`, seen). Test: "connect refuses an address without a name of a server".
- **30.** Nekyia serves a route file that is a link, and `backup` saves the link without a warning, but `restore` now refuses the whole backup because of it. The owner finds out when they need the backup (`src/install.blood:480`, new, seen). Test: "a backup that cannot be restored is not called done".
- **31.** `uninstall` leaves the access to the cluster in `/var/lib/nekyia-before` after a cut-off change, and in every `/var/lib/nekyia-before-*` (`src/install.blood:293`, new, seen). Only root can read them, and the account is removed when the cluster answers. These copies are also never cleaned up while Nekyia stays installed (read). Test: "uninstall leaves no access to the cluster in older copies".
- **32.** A setup that worked before is refused now: a file serves a name on port 80, and the cluster passes the same name on unopened on port 443. The cluster route gets `NameUsedByFile` (seen in a trial). The author chose this for every port, and it is safer, but the owner should know.
- **33.** `undo` brings back a route in a file for a name that the cluster uses by now with another path. `expose` refuses that. The preview does show what ends (`src/expose.blood:335`, read).

### Checked and found good

By a test that passes:

- `expose` refuses a name that the cluster serves, also for another path, and writes nothing. Another name is still free.
- After three failures in a row, the names from before the first one are still there.
- No form of `--confirm` reaches the owner.
- A backup from before any name was allowed can be restored.

By reading only:

- `restore` checks the backup again in a folder of root and uses that copy, so a change during the copy does not matter. Links, pipes and devices are refused there.
- The folders `*.part` are in folders of root, and are removed before they are used.
- The new version stays marked as unchecked from before the swap until it is healthy.

### Not checked

- Nothing was run with systemd, k3s, a real full disk or a real power failure. One small container was used for the commands of 20a.
- Whether 512 MB is enough for a home with many open connections, and what the second pass over the table costs for each request.
- `install.sh` and `tools/make-release.sh` were not run.

## The first review

The text below is from the reviewer and describes the code before the repairs.

## Findings

The code was read at commit d9140f7. `src/review_install_tests.blood` holds 21 tests, of which 14 pass and 7 fail. Each failing test shows a finding below, and stays failing until the fault is repaired. Until then `tools/check.sh` fails too.

The tests use files in memory, a clock for tests, and a fake for `cp`, `rm`, `mv`, `install` and `systemctl`. No server, container or cluster was used. "Seen" means that a test showed it. "Read" means that nothing was run.

Run them with `blood test src/review_install_tests.blood -k "review: "`.

### Serious

**1. After an interrupted upgrade, the version before cannot be found** (I11, seen). `src/install.blood:168-189` puts the new program in its place and then waits up to 30 seconds for it. The version before is only at `previous.old` until the end, and `rollback` looks only at `previous` (line 317). When the power fails or the session ends in between, the new version stays, although nobody checked it. `rollback` then answers `NO_VERSION_BEFORE`, or goes back two versions (read). A second `upgrade` says that there is nothing to do (line 294, read).
Test: "after a power failure during an upgrade, rollback still finds the version before".

**2. Trying again after a failure can destroy all names and routes** (I11 and I12, seen). `put_state_back` (`src/install.blood:159-165`) deletes the data before it copies the saved state back. If that copy fails, for example on a full disk, the saved state is the only one left. The next `upgrade`, `rollback` or `restore` begins with `save_state`, which deletes it (line 152). No answer warns about this or names the folder (read). After such a failure the service is also not started again (lines 181-184, read).
Test: "when the copy cannot be put back, trying again does not destroy it".

**3. A failed upgrade ends the emergency stop** (I13 and I15, seen). The state is copied while the service still runs. A `pause` that comes while the new version is checked is gone when the old state is put back (`src/install.blood:173` and `183`, and `427` for `restore`). The same holds for a `disallow` and for lines in the log of changes (read).
Test: "an emergency stop that starts during an upgrade stays on when the upgrade fails".

**4. A second `uninstall` forgets that Traefik is still off** (I17, seen). `turn_traefik_on` (`src/install.blood:337-346`) removes its file first and starts k3s afterwards. If that start fails, the answer says to run `uninstall` again. The second run no longer sees the file (line 350), says that it is done, and does not mention Traefik. The home then has no gateway.
Test: "uninstall says so when Traefik does not come back, also the second time".

**5. to 8.** These have a way to use them, so their details are in the private file and not here:

- 5: Which route wins when a file and the cluster serve the same name needs a second look (`src/table.blood`, seen).
- 6: The size of the table of routes has no limit (`src/table.blood`, seen).
- 7: The answer to somebody without rights needs a second look (`src/install.blood`, seen).
- 8: The preview of `restore` does not say enough (`src/install.blood`, seen).

### Small

- **9.** `connect` accepts an address without a server, with a user and a password, with `?` or `#`, with a space, and with a line break (`src/follow.blood:24-27`, seen). Only the owner can give one. Test: "connect takes only an address that is encrypted and has no user in it".
- **10.** `restore` accepts a backup with the version `99.0`, `new` or nothing, because an unclear version does not count as newer (`src/install.blood:408`, seen). Test: "a backup without a clear version is refused".
- **11.** Extra characters after the signature of a release are ignored (`src/release.blood:39-45`, seen). The program itself is still checked, so this changes nothing that runs. Test: "there is only one way to write a release".
- **12.** `restore` waits only for the right version to answer, and does not check ports and routes as an upgrade does (`src/install.blood:424`, read). After a failed `restore` it says that everything is back, without checking (line 429, read).
- **13.** `uninstall` removes the access to the cluster also when the account there could not be removed. If a later step fails, the warning about the account is lost, and a second run does not try again (`src/install.blood:362-365`, read).
- **14.** `install` answers that all is well when the program and the unit exist, also if an earlier run stopped before the service was started (`src/install.blood:223-226`, read).
- **15.** A change by root goes on when it cannot be logged (`src/install.blood:194`, read). A change by an agent is refused then.
- **16.** `connect` ignores the answer when Nekyia gives no confirm value for the new account, and goes on to turn Traefik off (`src/connect.blood:236-242`, read).
- **17.** There is no command to disconnect a cluster (read).
- **18.** `tools/make-release.sh` does not check the form of the version, so it can make a release that nobody can install (read).
- **19.** The service has no limit on its memory (`SERVICE` in `src/install.blood`, read).
- **20.** Five smaller points about the status, backups, the size of lists and the addresses of services are in the private file.

### Checked and found good

By a test that passes:

- No Gateway or route of the cluster serves a name or port outside the boundary (K1, K2, K3).
- Only an exact `ReferenceGrant` opens a service in another namespace (K5), and namespaces and labels of a listener are kept (K6).
- An `EndpointSlice` with an address of this server's loopback, a link-local or a multicast address is not used, and neither is an `ExternalName` (K8).
- A Gateway cannot name a certificate outside its folder or of another namespace (K10).
- The token is in no preview, answer or log, and only the owner connects, not during the emergency stop (K12, K18, K19).
- A broken list is refused, and an empty list that is valid removes the routes (K15, K21).
- A saved copy that was changed cannot open more than the boundary (K17).
- A changed head of a release is refused, also when it is signed again with other line ends, numbers or lines (I4).
- A new version counts as healthy only with every port and every route (I10), and one that does not answer is taken back with its state.
- `rollback`, `upgrade` and `restore` are refused during the emergency stop (I15).
- `uninstall` works with the cluster off and says that the account stays (I17), and leaves a Traefik alone that Nekyia did not turn off (I18).

By reading only:

- The client follows no redirect, so the token goes to no other server (K16). It trusts only the authority of the cluster (K14).
- The signature is checked before anything in a release is used, and the program is written from memory, so a file that is replaced in between does not matter (I1, I2, I6).
- `install.sh` runs nothing before its checks, also when it is cut off (I21).
- The workflow has rights to read only, uses no secrets, and pins its actions to commits (I23). Its base images are pinned by tag and not by digest.

### Not checked

Nothing was run on a real server, with systemd, with k3s, or in a container. That leaves open: a real full disk and a real power failure (I11, I12), links in the folders of the service (I7), a wrong or expired certificate against a real server (K14), status conflicts with other controllers (K20), a `connect` that stops halfway (K22), and `install.sh` with another `PATH` (I21). `tools/cluster-test.py`, the conformance tools and `cluster.yml` were not read.

## What happened after the fourth look

Written by the author of the code on 2026-12-29. No second agent has looked at this fourth round of repairs yet.

- **Repaired:** 44 to 47, and the small part of 34b that was left. All 5 tests of the fourth look pass, and so does its private one.
- **45:** the mark of a change that did not end now stays while any name or route file of the good copy is missing. An owner who removed them on purpose can end the message with the command that it shows.
- **38, stricter again:** in its own copy, Nekyia takes links only between the route files, where only root can write.

The text below is from the reviewer and describes the code before these repairs.

## Fourth look

2026-12-29 · by the reviewer, who did not write the repairs

This looks at commit 219b9e0 and at the certificate commit b2fbaec, compared with 349cbf6. There is **one serious finding, 44**, and it is new. The rest is small.

All 48 older public tests of the review pass, and none was changed. The 14 tests of the author pass, and so do the 16 older private ones that should. `src/review_repairs_3_tests.blood` has 5 new tests, of which 1 passes and 4 fail. The failing ones stay until the faults are repaired, so `tools/check.sh` fails until then. Run them with `blood test src/review_repairs_3_tests.blood -k "fourth: "`.

"Seen" means that a test or a command showed it, "read" that nothing was run.

### Was a test loosened?

No. A route in that test now costs 65, for 64 matches and one address. 63 routes cost 4095 and fit into 4096, and the other 7 are refused. The new numbers follow from the new rule and are still exact.

### Verdict for each finding

| Finding | Verdict | How it was checked |
|---|---|---|
| 34a | Repaired. A route in a file keeps its name also when it is refused or names a wrong Gateway. `explain` does not say so, see 46 | Seen |
| 34b | Repaired for the memory. A small part about time is left, details are private | Seen |
| 34c | Repaired. The service is stopped first, and a link is removed and not followed | Seen |
| 35 | Partly. Lost names are remembered, lost route files are not, see 45 | Seen |
| 36, 37 | Repaired | Seen |
| 38 | Repaired for both cases | Seen |
| 39 | Repaired. The preview still says that it restarts k3s when k3s is gone | Seen, the last point read |
| 40 | Repaired for names that a file has or that are over the limit. Names that the owner has not allowed are still left out, see 47 | Seen |
| 41 | Repaired | Seen |
| 43 | Repaired | Read |
| 3, 42 | Left as they are on purpose | Not checked again |
| Certificate for an authority | Good. The command in the advice gives `CA:FALSE` with OpenSSL 3.0, 3.5 and 4.1 and with LibreSSL 3.3 | Command seen, message read |

### Serious

- **44.** One step of `restore` needs another way. Details are only in the private file (new in 219b9e0, seen in a test, its commands were run in a container). It should be repaired before a release.

### Small

- **45.** Whether something is lost is decided by `gateway.yaml` alone (`src/install.blood:190` and `209`, seen). There are two gaps. In both, the good copy is still there under a name with a time, and the preview of the next change names it. After that change, `doctor` is silent.
  - The power fails between the two moves that swap the route files. The names are there and the route files are not. The next change removes the mark. This is a short moment, and the test found it after 2 of the 50 steps at which it stopped a `restore`. Test: "after route files were lost, the next change still says where they are".
  - After a loss, the owner allows one name again. The next change then takes that as whole. Test: "allowing one name again does not hide where the others are".
- **46.** A file keeps a name and its route cannot be served, while the cluster serves a pattern around it. `explain` then says "No route matches this name and path" and advises `expose`, and does not name the route in the file (`src/look.blood:352`, seen). `status` does report that route (read). Test: "explain names the route in a file that keeps a name and is not served".
- **47.** When the owner has allowed only some names of a cluster route, `routes` and `status` do not say that the others are left out. Only the state in the cluster does (`src/look.blood:126`, older than these repairs, seen). Test: "status and routes tell that a name of a served route is not allowed".

### Checked and found good

By reading only, unless it says otherwise:

- `save_state_and` writes the name of the good copy before it moves that copy. When the power fails in between, `good_copy` falls back to `/var/lib/nekyia-before`, where it still is.
- A copy is never moved into another one that has the same name.
- `restore` keeps the chosen copy, and names the exact folder when it fails.
- The mark `/var/lib/nekyia-unfinished` is in a folder of root, so the service cannot choose which copy is named.
- `remove_access` runs after the service has stopped, and looks at the kind of `saved` without following it (seen).
- `Table.owned` holds only names inside the boundary, and comes only from files.
- A route pays for its addresses once, also with more than one parent. A route without a place in the table keeps no addresses (seen).

### Not checked

- Nothing was run with systemd, k3s, a real full disk or a real power failure. The fake stops the system commands, but files that Nekyia writes itself are still written after the stop.
- Whether visitors wait while a large table is made.
- The benchmark and its workflow, as asked. `tools/traffic-test.py`, `install.sh` and `tools/make-release.sh` were not run.

## Fifth look

2026-12-29 · by the reviewer, who did not write the repairs

This looks at commit 991c732 (the repairs of the fourth look) and 689fb7a (the changes for the agreement between the works), with 27a30d8, which accepts decision 0008. There is **one serious finding, 50**, and it is of a class that three rounds of repairs have each left in another form. The rest is small. The benchmark was left out, as asked.

All 50 older public tests of the review pass, and none was changed. The 16 tests of the author and the 3 of the connect tests pass, and so do the 16 older private ones that should. `src/review_repairs_4_tests.blood` has 2 new tests, both failing, each a small fault. Run them with `blood test src/review_repairs_4_tests.blood`.

"Seen" means that a test or a command showed it, "read" that nothing was run. The commands for 50 and for the keys were run in `debian:13-slim` with `--memory=1g --cpus=1 --network none`, and the containers were stopped.

### The fourth look's findings

| Finding | Verdict | How |
|---|---|---|
| 44 | Repaired. `restore` of an own copy removes the cluster file before it copies the new one, so it writes through no link | Seen |
| 45 | Repaired for allowed names and route files in /etc/nekyia/routes. Two small gaps are left, see 48 and 49 | Seen |
| 46 | Repaired. `explain` now names a route in a file that keeps a name without being served | Seen |
| 47 | Repaired. `routes` and `status` now say that a name of a served cluster route is not allowed, or is left out | Seen |
| F1 | Repaired, the same as 44 | Seen |
| F2 | Repaired. Links in the data of an own copy are refused, not followed. `names_allowed` reads `gateway.yaml` only when it is a real file | Seen |
| F3 | Repaired. A refused route stops looking for more addresses, and the addresses are sorted, so the time no longer grows with their square. Eight routes with 1000 addresses each took 0.26 s, as did one | Seen |
| 3, 42 | Left as they are on purpose | Not checked again |

### Answers to the questions

1. **Is the own copy that a link or a pipe makes impossible to restore clear enough?** Only partly (seen). The refusal names the path, for example "data/other.json is a link or no file". But it then says "Put the file itself there", which the owner cannot do in a copy that only root can reach. For an own copy the message should say to remove that file as root. Small, see 51.
2. **New faults?** One serious, 50, and the small 48 and 49. I went through every command that root runs in `src/install.blood`. The ones that write into or read from a folder that the service owns are `cp -a` of the data in `save_state_and` and `backup_state`. The others write into folders that only root can change (`$STATE_BEFORE.part`, `$RESTORE_FROM`, `/usr/local/lib/nekyia`), move between them, or read files that only root writes.
3. **The new parts.** `lacks` and `names_allowed` work, with the gap 48. The shorter `end_change` keeps the mark only while the good copy is elsewhere, which is right. The end of `restore_state` removes the mark because the owner chose the state, which brings 49. The break in `add_world` and the sort in `resolve` repair F3. `missing_part` and the new part of `explain` repair 47 and 46.
4. **The keys (B).** An agent is in the group `nekyia`, not in `nekyia-keys`, so it cannot read a key through the group. On a fresh install the folder becomes `2750 root:nekyia-keys` (seen), and an agent could not list it. `groupadd` is guarded by `has_group`, and run as `--system`; when the group exists it is reused. Two small points, see 52. I did not find a moment during install, upgrade, rollback, restore or uninstall when an agent gains the group `nekyia-keys` or reaches the folder.
5. **`connect --config FILE` (B).** The file is read by root, but only after the running Nekyia has said that the caller may connect. An error never carries a part of the file, so the token cannot reach an answer, a log or the list of processes (read and seen in the generic messages). The token is sent only to the server that the configuration names, and that address must be `https://NAME:PORT`. `uninstall` leaves a cluster alone that came with `--config`: it only forgets it, and does not remove the account (seen in the code and the preview). Two small points, see 53.

### Serious

- **50.** One recursive copy that root makes needs another way. The folder is the one that the service owns, and the service can change it while root copies it. Details are only in the private file (new in the sense that the earlier repairs do not cover it, seen in a container; the full chain to a read by the service could not be driven from a Blood test). It is the same class as 20a, 44 and F1, and should be repaired before a release.

### Small

- **48.** A route that `expose` made, whose file is in `$DATA/routes`, is not counted when Nekyia decides whether a cut-off change lost something. `lacks` compares only the allowed names and the files in `/etc/nekyia/routes`. So when such a route file is the only thing lost, the mark is removed and `doctor` goes silent, although the good copy still has it (`src/install.blood:197`, seen). Test: "routes made with expose that are still lost are not forgotten".
- **49.** After a second cut-off change, the good copy moves to a folder with a time in its name, and `doctor` names the new place. But the owner who still runs the older advice `sudo nekyia restore /var/lib/nekyia-before` gets a preview that does not say this is no longer the good copy, and a restore of it removes the mark and orphans the real copy (`src/install.blood:682`, seen). The copy stays on the disk. Test: "the preview of a restore says when another copy is the good one".
- **51.** The refusal for a link in an own copy tells the owner to put the file itself there, which does not fit a copy of root (see question 1, read).
- **52.** The group and mode of `/etc/nekyia/certificates` are set only on a fresh install. An upgrade does not correct a folder that an earlier version or the owner left with the group `nekyia`, so a key in it could stay readable by an agent (seen that such a folder lets an agent read, read that upgrade does not change it). And when a group `nekyia-keys` exists already with a member, the install reuses it, and that member can read the keys (read). Both need something from before the install, so they are small.
- **53.** `connect --config` reads the file size with `stat`, which follows a link, and then reads the file; a configuration that is a link to an endless device is read without a size limit. And the certificate of the authority may be a path, which root then reads from anywhere. Both only harm the owner who runs the command, so they are small (read).

### Checked and found good

- Every command that root runs in `src/install.blood`, for the question who can write at each path and what a link would do. Only the copy of the data folder is a worry, see 50.
- `uninstall` forgets a cluster that came with `--config` and keeps its account; it removes the account only for a cluster that Nekyia set up itself (seen).
- A token from `connect --config` does not reach an answer, a log or the list of processes (seen in the messages, read in the code).
- On a fresh install an agent cannot read a key or list `/etc/nekyia/certificates` (seen).
- `restore` of an own copy takes a link only between the route files, where only root writes, and refuses one in the data (seen).

### Not checked

- Nothing was run with systemd, k3s, a real cluster, a real full disk or a real power failure. The fake stops the system commands, but files that Nekyia writes itself are still written after the stop.
- The full chain of 50 to a read by the service was not driven from a test; the copy and the `chown` were shown in a container.
- Whether `cp` on the owner's real system behaves as coreutils 9.7 did.
- `tools/cluster-test.py`, `tools/fake-cluster-test.py`, `tools/install-test.py`, `install.sh`, `tools/make-release.sh`, and the benchmark, as asked.

## Sixth look

2026-12-30 · by the reviewer, who did not write the repairs. This is a short look, as asked.

This looks at commit 46f5a5d. No serious fault is left; I found nothing new to report, and I added no test file, because there is nothing failing to show. All 52 older public tests of the review pass unchanged, and so do the author's 23 tests, including the new ones. "Seen" means a test or a command showed it, "read" that nothing was run.

1. **Is 50 (F4) repaired?** Yes (seen). `copy_data` copies the data folder and then runs `find COPY ! -user nekyia -print -quit`, and uses the copy only when nothing is found. I tried to break it in a container, the same way as in the fifth look: over 400 copies while the service kept swapping a sub-folder for a link to a folder of root, every copy that pulled in a file of root was refused, and no copy that was used held one. `cp -a` keeps the owner, so a file of root in a copy is always caught; the service cannot make root own a copied file, a hard link to a file of root is refused by the kernel and still belongs to root, and the copy is checked in a folder only root can reach, so it cannot change between the copy and the `find`. The two places where root copies the data folder while the service runs, `save_state_and` and `backup_state`, both use this guard. A neutral note is in the private file.

2. **Are 48, 49, 51, 52 and 53 repaired?** Yes.
   - 48: `lacks` now also compares the route files in `$DATA/routes`, so a route that `expose` made and that is lost is noticed (seen, my earlier test "routes made with expose that are still lost are not forgotten" now passes).
   - 49: the preview of a `restore` now names the good copy whenever the chosen folder is not it, so the owner is warned before restoring a stale own copy (seen, my earlier test "the preview of a restore says when another copy is the good one" now passes).
   - 51: the refusal for a link in an own copy now says to remove it with `sudo rm`, instead of telling the owner to put the file itself there (read).
   - 52: `protect_keys` sets the folder of the keys to `2750 root:nekyia-keys` on every upgrade and rollback, not only on a fresh install, so a folder left with the group `nekyia` is corrected. `key_reader_lines` warns after install and upgrade when the group `nekyia-keys` has members, and says how to remove each (read).
   - 53: `connect --config` now reads the file and the certificate of the authority with `read_regular`, which refuses a device or a pipe that could go on forever (read).

3. **Did these repairs bring new faults?** None that is serious.
   - `protect_keys` on every change of the program resets the folder of the keys each time. It runs as root on a folder that only root can reach, so it is safe; it does undo a group or mode that the owner set there by hand, which is at most a small surprise (read).
   - `key_reader_lines` shows the member names of the group and the command to remove them. The names are not secret, and Nekyia does not run the command, so following it only removes a reader (read).
   - The advice in the new messages (`sudo rm` a named file in an own copy, `sudo gpasswd --delete`) is safe to follow: each names one path or one user, quoted (read).
   - `read_regular` in `connect` is bounded and refuses a device or pipe. It still follows a link and reads the named file as root, but only the owner can run `connect`, and a part of the file never reaches an answer (read).
   - Small, not new: when `find` in `copy_data` itself fails, the half-made copy in `$STATE_BEFORE.part` is left behind, because it is removed only when a foreign file is found. This wastes space and is not a security problem (read).

### Not checked

- Nothing was run with systemd, k3s, a real cluster, a real full disk or a real power failure. The commands for 50 were run in `debian:13-slim` and the container was stopped; whether `cp` and `find` on the owner\'s real system behave the same was not checked.
- `tools/install-test.py`, `install.sh`, `tools/make-release.sh`, and the benchmark.
