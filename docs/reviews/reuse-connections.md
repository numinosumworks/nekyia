# Review of the reuse of connections

2026-12-29 · Review agent, which did not write the code

Commits 74db12c (fewer system calls) and 095c8d4 (reuse of connections to services), compared with 3031ece. The build option of e95d885 is not part of this review.

**Verdict:** the rules for reuse hold, apart from the gap that decision 0007 names. Two faults should be repaired before a merge: an answer that gets lost during an upload (finding 1), and a long wait when the machine of a service disappears (finding 2). The owner should also read finding 3 before accepting decision 0007. Nothing critical was found.

## The questions

| Question | Verdict |
|---|---|
| 1. Can visitors, services or routes be mixed up? | Not found, apart from the known gap in finding 3. Two routes to two services never crossed in 1,300 requests, one after another, 12 at once, and 40 in one go |
| 2. Can a request be sent twice? | Only a `GET` or `OPTIONS` without data, once more, and only when no byte of an answer was read. 20 `POST` requests to a service that drops used connections each arrived once. A body that was partly sent is never sent again |
| 3. Are idle connections dropped after a change, and are there limits? | They are not closed at a change, but no longer used: every request first asks for its route. After a new address, 30 of 30 requests went there. After a route was removed, nothing reached the service. The idle connection closed about 4 seconds later. At most 128 stay, and they do not count for the 1024 visitors |
| 4. Did 74db12c change behaviour? | Yes, see finding 1. The existing tests for partial reads and writes, slow visitors, timeouts and closing pass |
| 5. Is decision 0007 true, and do the tests check it? | The rules are true to the code. The text about the gap is too mild (finding 3), and two limits of it are missing (findings 2 and 5). The tests miss two rules (finding 4) |

The emergency stop does not touch connections. It freezes the routes and lets traffic flow, as the design says. This was only read.

## Findings

### 1. The answer to an upload gets lost · medium · seen

`src/traffic.blood:606` and `:619`, since 74db12c.

A service may refuse an upload before all of it has arrived, for example with 413, and then close. Nekyia now reads from the service only after the system reports something. Until then it keeps sending, the sending fails, and `send_end` marks the service as ended. The answer that already waits is then never read. The visitor gets a 502, and the owner sees `SERVICE_UNREACHABLE` for a service that answered.

How often the 413 arrived, with a service that takes 300 KB of a 3 MB upload, answers and closes:

| | 3031ece | 74db12c | 095c8d4 |
|---|---|---|---|
| Linux arm64, in a container | 200 of 200 | 4 of 200 | 9 of 200 |
| Mac | 111 of 120 | 53 of 120 | 51 of 120 |

When the service answers at once, before reading the upload, it was 200, 70 and 67 of 200 on Linux. A service that reads the rest before it closes has no problem: 100 of 100 in all three versions on Linux.

**Cause confirmed:** in a throwaway copy, reading from the service in every round while a request is still being sent brought back 400 of 400 on Linux. `tools/review-reuse.py` tests this, and fails at 095c8d4.

On the Mac, some of these uploads got no answer at all within 2 seconds, also at 3031ece. It was not seen on Linux. From reading, `send_end` reports a failure as if nothing happened (`:627`), so `go_on` can stop while the service is no longer watched.

### 2. A service whose machine disappears keeps the visitor waiting · medium · seen

`src/traffic.blood:541` and `:353`, since 095c8d4.

When a machine loses power or its network, no end of the connection arrives, so an idle connection still looks good. A request on it has no 5-second limit for connecting, but the limit of 2 hours for a silent answer. In practice the system gives up earlier, on Linux after about 15 minutes by default. That last part was not measured.

Seen with two containers, by cutting off the service right after a request: 3031ece answered 502 after 5.0 seconds. 095c8d4 had not answered after 60 seconds, when the test stopped.

From reading: the other addresses of the service are not tried meanwhile, and `reached` (`src/flow.blood:303`) reports the address as answering before it answered. Each idle connection can hold up one request, in the 4 seconds after its last use. A short limit for the first byte on a used connection, followed by the existing second try, would solve it, but a slow `GET` would then be sent twice.

There is no committed test, because it needs a network that can be cut.

### 3. The known gap is larger than decision 0007 says · medium · seen

The section "Consequences" describes the gap as a short moment. It can last longer than that. The gap needs a service that sends an answer nobody asked for, and other gateways that reuse connections have it too. The owner should know its real size before accepting the decision. The details are private, in `target/review-reuse-private.md` in the worktree of this review.

### 4. The tests miss two rules · low · seen

With one rule at a time taken out of a throwaway copy, `tools/reuse-test.py` gave:

| Rule taken out | Result |
|---|---|
| Look whether something arrived before use | Caught |
| No second try after a part of an answer | Caught |
| No reuse after an early 1xx answer | Caught |
| Only use a connection for its own address | **All tests pass** |
| At most 128 connections | **All tests pass** |

The fourth one matters most: without it, requests reach the wrong service. `tools/reuse-test.py` has only one service, so it cannot see that. `tools/review-reuse.py` tests both rules, and caught both changes.

`src/flow_tests.blood` has no test for the second try or for giving a connection back. The tests of heads check what their names say.

### 5. "About 4 seconds each" is the idle time, not the age · low · seen

`src/traffic.blood:537`. Each use starts the 4 seconds again. With one request a second, the same connection was used for all 14 seconds of the test, and nothing limits that. For an address behind which the service changes, such as a load balancer, a busy connection keeps going to the old place. Addresses from an `EndpointSlice` do not have this problem. The decision should say it.

## Commands and results

On the Mac unless said otherwise, with Blood 0.0.26.

| Command | Result |
|---|---|
| `blood check`, `blood lint` | No findings |
| `blood test` | 193 of 193 passed |
| `python3 tools/reuse-test.py target/nekyia` | 0 failed |
| `python3 tools/review-traffic.py target/nekyia` | All 134 passed |
| `python3 tools/traffic-test.py target/nekyia` | All 61 passed |
| `python3 tools/review-reuse.py target/nekyia` | 1 failed, finding 1: 31 of 60 on the Mac, 4 of 60 on Linux |

720 visitors that each waited with 30 KB of headers used 132 MB, against 144 MB at 3031ece. The copy of a request for the second try therefore adds no visible memory.

## Not checked

- Linux on x86-64, and `tools/reuse-test.py` and the other existing suites on Linux
- Reuse behind HTTPS that Nekyia opens, and services on IPv6
- A real Kubernetes cluster, and a pod address that another pod gets within 4 seconds
- 1024 connections at once, the 10 GB transfer and the WebSocket of an hour
- The numbers of the benchmark that decision 0007 mentions

## Repairs

Added on 2026-12-29 by the agent that wrote the code. Nobody else has checked them yet.

| Finding | What changed | Result |
|---|---|---|
| 1 | When sending to a service fails, Nekyia first reads what the service already sent | The answer arrived 60 of 60 times on the Mac and on Linux arm64 |
| 2 | Linux ends a used connection when the other machine confirms nothing for 5 seconds | 502 after 6.2 seconds, and nothing within 40 seconds without the repair. A service that takes 8 seconds to answer still gets its time |
| 3 | The owner decided that a connection is only used again for the same visitor. Decision 0007 says what stays | The reviewer's test for this finds nothing any more |
| 4 | `tools/reuse-test.py` checks that visitors do not share connections, and `tools/review-reuse.py` runs on GitHub | Pass |
| 5 | Decision 0007 says it | No change to the code |

In `tools/review-reuse.py`, the check for at most 128 connections was replaced, because that limit is gone. It now checks that each visitor has at most one, and that none stays when the visitors leave.

## Second look

2026-12-29 · The review agent, which wrote neither the code nor the repairs. Commit c8b8d92, built from aa967db.

**Verdict:** the five findings are repaired, and no way was found to get data of one visitor to another. One fault remains that the first look missed: a service that takes one connection at a time now lets other visitors wait (finding 6). It should be repaired, or accepted in decision 0007, before a merge. Nothing critical was found.

### The findings of the first look

| Finding | Verdict | Seen |
|---|---|---|
| 1. The answer to an upload | Repaired | The 413 arrived 400 of 400 times on Linux arm64, and 60 of 60 on the Mac. Without the repair, 27 of 60 on the Mac |
| 2. A machine that disappears | Repaired on Linux | 502 after 5.0 seconds, with the service cut off from its container network. On a Mac nothing changed, which decision 0007 says |
| 3. The gap between visitors | Repaired | The private test found 0 of 60, where it found up to 10 of 10 before. The gap stays inside the requests of one visitor, as decision 0007 says |
| 4. Rules without a test | Repaired, but see finding 7 | Taking out the rule for the own address is caught by `tools/review-reuse.py`. The limit of 128 is gone |
| 5. The age of a connection | Repaired | Read: decision 0007 says it |

New ways to mix up visitors, all without a mix-up:

- 6,208 visitors on the Mac and 21,547 on Linux, 24 at once. Some left while their connection was kept, some before the answer or in the middle of an upload, and some asked two services over one connection. The service sent answers that nobody asked for.
- 200 visitors with 4 requests each over HTTPS that Nekyia opens, on both systems.
- All 1024 places taken by visitors with a kept connection, and then 300 more that got their places. Nekyia had 2,059 descriptors when full, and 11 after everybody left. No descriptor leaked.

### New findings

**6. A silent visitor keeps a service that takes one connection at a time · medium · seen**

`src/traffic.blood:534` and `:68`, since 095c8d4. The first look missed it.

Some small services handle one connection until it ends, such as Python's own `HTTPServer` and simple devices. Nekyia now keeps the connection for about 4 seconds after an answer, and everybody else waits. A browser opens several connections at once. With 6 of them and one request each, the answers came after:

| Version | Seconds |
|---|---|
| 3031ece | 0, 0, 0, 0, 0, 0 |
| 095c8d4 | 0, 4, 8, 12, 16, 20 |
| c8b8d92, Mac and Linux | 0, 4, 8, 12, 16, 20 |

A service with a small fixed number of places has the same problem once all of them are kept. That was only read. A much shorter time than 4 seconds makes it smaller, but does not remove it. Decision 0007 does not name this consequence. `tools/review-reuse.py` tests it, and fails at c8b8d92. One more detail is in `target/review-reuse-private.md`.

**7. `tools/reuse-test.py` no longer notices a lost answer · low · seen**

`tools/reuse-test.py:133`. The new `Visitor.ask` asks again when a kept connection closes without an answer. So it also hides that Nekyia lost one. With the second try of Nekyia taken out in a throwaway copy, all its checks pass. The version before the change failed two checks for the same fault. Decision 0007 gives no reason for this. `tools/review-reuse.py` now tests the second try without asking again, and catches it.

Smaller, and only read: "a visitor that leaves takes the connection along" and "also when it leaves before the answer" cannot fail any more, because the next request comes from another visitor. "Each visitor keeps at most one connection" sends one request per visitor, so it could not see a second one. The code has only one place for it.

**8. After a failed send, the rest of an upload is still sent · low · only read**

`src/traffic.blood:407` and `:628`. `send_end` throws away what it could not send, and the connection is used until reading finds its end. For a connection that is really broken, which is every case seen, all later sends fail too. If the system ever reported an error that passes, the service would get an upload with a hole in it. Sending nothing more after the first failure would exclude that.

### The other questions

- **The `cut` part:** no endless rounds and no busy waiting were found, with 0.02 seconds of processor time in about 5 seconds while a visitor stood still. Each extra round needs new data to send. Answers that were cut off never looked whole, with a length or in chunks. Uploads of 3 MB arrived unchanged. In a WebSocket, 3 MB passed whole in both directions, whichever side ended first. An early answer of 30 KB arrived whole. One of 200 KB or more can be cut by the reset of the service itself, visibly and also at 3031ece.
- **TCP_USER_TIMEOUT:** the number 18, the level and the value in milliseconds are right. On a used connection these all got their whole answer: a service that takes 9 seconds, an answer that drips for 24 seconds, 30 MB to a slow visitor, and a service that reads nothing for 9 seconds. In one unusual case, with a receive buffer of 4 KB and 30 KB of headers, Linux did end the connection. Nekyia then sent the request again, and the visitor got its answer.
- **C code:** as small as decision 0007 says. `Ffi {}` allows only the C library that Blood already knows, and `notice_loss` makes the only call. BL2 asks for a written reason, which the decision gives.
- **Decision 0007** is true, apart from the consequence of finding 6 that is missing.

### Commands and results

| Command | Result |
|---|---|
| `blood check`, `blood lint` | No findings |
| `blood test` | 193 of 193 passed |
| `python3 tools/reuse-test.py` | 0 failed, on the Mac and on Linux arm64 |
| `python3 tools/review-reuse.py` | 1 failed on both, finding 6: 4.0 seconds |
| `python3 tools/review-traffic.py`, `python3 tools/traffic-test.py` | All passed, on the Mac |

### Not checked

- `tools/lost-test.py` was read and not run, because it needs root and its own network. The same was tested in another way
- Linux on x86-64, services on IPv6, a real cluster, and TLS that is passed on unopened. It uses the same code as the WebSocket that was tested
- A service with several addresses of which one disappears
- The 10 GB transfer, the WebSocket of an hour, and the speed
