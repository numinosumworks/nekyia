# Step 1: throwaway test

**Question:** can Blood pass large transfers and long connections on, without keeping them in memory, and read the name of an encrypted connection without opening it?

## Decisions

- The program is in `proof/`, outside the product, and is deleted afterwards. Only the results stay.
- It copies the raw connection. Blood's web server keeps uploads in memory, so it is not used.
- One thread watches all connections with `std.sys.Poll`. At most 64 KiB wait for a side that does not take them. Then the other side is not read any more.

## Tasks

- [x] The name in the first message of TLS: tests for messages that are cut or strange, then the code
- [x] The program, and `proof/run.py` with its own services, a WebSocket client and checksums
- [x] A small run on the Mac: 0.3 GB and 5 seconds
- [ ] The full run on GitHub, x86-64 and arm64: 10 GB down, 10 GB up, a WebSocket for 600 seconds, the name
- [ ] `docs/proof.md`

## End check

`python3 proof/run.py target/proof 10 600` prints `PASS`, with every checksum correct and a peak under 64 MB.
