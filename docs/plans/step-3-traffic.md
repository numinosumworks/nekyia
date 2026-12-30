# Step 3: traffic

**Goal:** requests, WebSockets and long streams pass through as they arrive, and the last working routes survive damage and a restart.

## Decisions

- **One thread carries all traffic.** It watches every connection and never waits for one of them. Other threads read files, look up names and check services.
- **The rules of the traffic are apart from the network.** `src/flow.blood` changes only buffers, so tests can try hostile requests without a connection. `src/traffic.blood` moves bytes between buffers and connections.
- **At most 32 KiB waits in each direction.** While that is full, Nekyia does not read more. There are at most 1024 connections. When all are used, the one that has been idle longest makes place.
- **Every request gets its own connection to the service.** Leftovers of one request can then never become the start of another one.
- **Nekyia writes the start of each request again** from what it understood, instead of copying it. Data in chunks is unpacked and packed again. What was unclear is refused with 400.
- **Only WebSocket may change the protocol.** `h2c` would let requests pass that Nekyia cannot read.
- **`X-Forwarded-*`, `Forwarded` and `X-Real-IP` from a visitor are removed,** because services trust them. Nekyia sets the name and `http` or `https`. It does not send the address of the visitor, because Blood does not report it without C code.
- **A damaged route file** leaves its last working version in use. That version is saved on disk, so this is also true after a restart.

## Tasks

1. Read and write the start of requests and answers
2. Data with a length, in chunks, and until the end
3. The flow of one connection, with error pages that show only a number
4. The network thread
5. Files: read, watch, save the last working version
6. `nekyia serve`, and a test with real programs in `tools/traffic-test.py`

## End check

`python3 tools/traffic-test.py target/nekyia` passes: hostile requests, 10 GB in both directions with memory under 50 MB, a WebSocket, a restart, and a damaged file. An hour-long WebSocket runs on GitHub.
