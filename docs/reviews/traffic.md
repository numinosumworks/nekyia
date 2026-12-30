# Review of the traffic

2026-12-28 · Review agent, which did not write the code

## Tests written from the design

This list was made from the design, the decision records, the rules and the assignment, before `src/` or an existing test was opened. Each test tries to break or get around Nekyia.

1. **Two readings of the length.** `Content-Length` twice with different values, twice with the same value, as `+5`, `5, 5`, `0x5` or empty, and together with `Transfer-Encoding: chunked`. All are refused, and the service sees no second request.
2. **Odd transfer codings.** `Transfer-Encoding: xchunked`, `chunked, chunked`, `identity`, `Transfer-Encoding : chunked`, and the header on HTTP/1.0. All are refused.
3. **Broken chunks.** A size of `FFFFFFFFFFFFFFFFF`, `-1`, `0x5`, a chunk without its ending and a bare line feed. The program stays up, and nothing after the broken chunk is read as a new request.
4. **Two names.** An address with another name than `Host`, two `Host` headers, no `Host`, and a `Host` with a space, a comma, an `@` or a path. All are refused.
5. **The same name written differently.** Capitals, a dot at the end, and a port behind the name reach the same route. `evil-home.example` and `home.example.evil` never match `*.home.example`, and neither does `home.example` itself.
6. **A path that gets around a rule.** With `/` to one service and `/admin` to another: `//admin`, `/./admin`, `/x/../admin`, `/%61dmin`, `/admin%2f..`, and `/adminx`. Each is refused or goes where the service's own reading of the path says it goes.
7. **A route outside the boundary.** A route file with a name, a port or a wildcard that is wider than the listener is not served and is reported. A route without names gets only the names of the listener.
8. **Hop headers.** A header named in `Connection` does not reach the service, and `Connection: host` or `Connection: content-length` cannot remove what decides the request.
9. **Forwarded headers.** A visitor who sends `X-Forwarded-For` or `X-Forwarded-Proto` cannot make the service believe a false address.
10. **Hostile text.** NUL bytes, bytes above 127, half a UTF-8 character in the name, path and headers, and a lone percent sign. The program stays up.
11. **Too much.** An endless header line, ten thousand headers, and an endless request line are cut off with an error, and memory does not grow.
12. **Slow visitors.** Many connections that send half a request do not stop another visitor, and are closed after a while.
13. **A second request after an upgrade.** A WebSocket request that the service refuses does not turn the connection into an open tunnel to the service.
14. **Broken encrypted greeting.** A TLS greeting with lengths that point outside it, cut in every place, without a name, with two names, and spread over many small records. The program stays up and passes nothing to the wrong service.
15. **A name in the encrypted greeting that differs from `Host`.** With HTTPS opened, a request for another name over a connection for the first name does not get past the listener of that other name.
16. **A bad answer from a service.** A service that sends two lengths, a broken status line, an endless header or closes halfway gives a plain error page or a cut connection, never a complete-looking answer.
17. **The error page.** It contains a number, and no address of a service, name of a route or file path. A name or path with HTML in it is not repeated.
18. **A damaged route file.** While running, a file is replaced by half a file, by an empty one, by one with deeply nested YAML and by one with invalid UTF-8. The last working routes stay in use, also after a restart.
19. **A damaged certificate.** A certificate with another key, an expired one, one for another name, and an empty file leave the old one working. The key never appears in the output.
20. **Hidden instructions.** A route whose name or label contains line breaks and commands does not add lines to the log.

## Tests added after reading the code

21. **Answers that nobody reads.** One visitor sends requests without end and never reads an answer. Memory does not grow.
22. **Unfinished uploads.** 1024 uploads that never end do not stop another visitor.
23. **A certificate from the future** is used as soon as its time has come, without a change to the file.
24. **A certificate that was taken away** is no longer used.
25. **Two files with the same name for a route.** The new file does not take away the routes that work.
26. **A visitor that waits before it reads** gets the whole answer.
27. **Unusual but common programs.** A service with a Latin-1 header, and a visitor that closes only its sending side.

`src/review_traffic_tests.blood` also tests misspelled and misplaced parts of a route, and the list that `kubectl get -o yaml` writes.

## How to run them

- `blood test src/review_traffic_tests.blood`
- `blood build nekyia.main -o target/nekyia`, then `python3 tools/review-traffic.py target/nekyia`. A number at the end, such as `22`, runs only that test.

Some of these tests failed at commit 40b4aac.

## After the repairs

2026-12-29 · The agent that wrote the code

All 9 Blood tests and all 134 checks of `tools/review-traffic.py` pass on the Mac. One test of the author wanted a name with a dot at the end refused. The review showed that such a name is valid, so that test now wants it read as the same name.

Two small remarks stay open: the start of a request is read again from its beginning for each piece that arrives, and the check for a public address looks only at IPv4.
