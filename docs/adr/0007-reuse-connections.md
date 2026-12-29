# 0007. Use connections to services again

- **Status:** Proposed
- **Date:** 2026-12-29

## Context

Nekyia opens a new connection to the service for every request. In [the benchmark](../benchmark.md), nginx and HAProxy pass 3 to 4.5 times as many requests. In a profile on a Mac, more than half of the active time went to opening and closing connections.

Using a connection again has a danger: when a service sends more than one answer, or an answer without a clear end, the rest of it could reach the next visitor.

## Decision

Nekyia keeps a connection after an answer and uses it for the next request to the same address, under these rules:

- The request is a `GET` or `OPTIONS` without data. It is not a WebSocket and has no login that belongs to the connection, such as NTLM.
- The answer is HTTP/1.1 and says exactly where it ends. The service did not say that it closes the connection, and sent nothing after the answer.
- Before the next request, Nekyia looks whether anything arrived. If so, it closes the connection.
- Nekyia keeps at most 128 connections, for about 4 seconds each.
- When the service closes such a connection without a single byte of an answer, Nekyia sends the request once more, on a new connection.

Every other request gets a connection of its own, as before.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Use them again, with strict rules | Fewer calls to the system for most requests | More code where a mistake mixes up visitors |
| A new connection for every request | Visitors cannot be mixed up | Slower |
| Use them again for every request | Fastest | A form could be sent twice, or a login could reach another visitor |

## Consequences

- A small gap stays: a service that sends an answer nobody asked for, at the moment the next request leaves, can still mix up visitors. Other gateways that use connections again have the same gap.
- A service can receive the same `GET` twice.
- `tools/reuse-test.py` tests the rules with a service that breaks them on purpose.
