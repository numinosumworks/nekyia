# 0007. Use connections to services again

- **Status:** Proposed
- **Date:** 2026-12-29

## Context

Nekyia opens a new connection to the service for every request. In [the benchmark](../benchmark.md), nginx and HAProxy pass 3 to 4.5 times as many requests. In a profile on a Mac, more than half of the active time went to opening and closing connections.

Using a connection again has a danger: when a service sends more than one answer, or an answer without a clear end, the rest of it could reach the next visitor.

## Decision

Nekyia keeps the connection to the service after an answer, and uses it for the next request of **the same visitor** to the same address. Nobody else ever gets it. These rules apply:

- The request is a `GET` or `OPTIONS` without data. It is not a WebSocket and has no login that belongs to the connection, such as NTLM.
- The answer is HTTP/1.1 and says exactly where it ends. The service did not say that it closes the connection, and sent nothing after the answer.
- Before the next request, Nekyia looks whether anything arrived. If so, it closes the connection.
- Each visitor has at most one such connection. It ends when the visitor leaves, or after about 4 seconds without a request.
- When the service closes such a connection without a single byte of an answer, Nekyia sends the request once more, on a new connection.
- On Linux, the system ends such a connection when the other machine does not confirm for 5 seconds that data arrived. A slow service is not affected.

Every other request gets a connection of its own, as before. The owner decided on 2026-12-29 that visitors do not share connections, after [a review](../reviews/reuse-connections.md).

**C code (BL2):** the last rule needs one call of `setsockopt` from the C library, because Blood cannot set `TCP_USER_TIMEOUT` yet. `package.blood` therefore allows C calls, and only `notice_loss` in `src/traffic.blood` makes one.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Use them again for the same visitor | A service that sends too much cannot reach another visitor | No gain for a visitor that opens a new connection for each request |
| Share them between visitors, as other gateways do | Faster for those visitors too | A faulty service can mix up visitors, for as long as it takes to answer |
| A new connection for every request | Simplest | Slower |
| Use them again for every request | Fastest | A form could be sent twice |

## Consequences

- A service that sends an answer nobody asked for can still confuse the requests of one visitor.
- **Another proxy in front of Nekyia counts as one visitor.** If it uses one connection for several people, they share the connection to the service too.
- A service can receive the same `GET` twice.
- The 4 seconds start again with each request, so a busy connection has no highest age. An address behind which the service changes, such as a load balancer, keeps the old service until a pause.
- `tools/reuse-test.py` tests the rules with a service that breaks them on purpose, and `tools/lost-test.py` cuts off the machine of a service.
