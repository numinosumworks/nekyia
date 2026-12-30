# Throwaway test

28 December 2026. Can Blood pass large transfers and long connections on without keeping them in memory, and read the name of an encrypted connection without opening it? **Yes.** The first approach passed everything on both processors.

The program was a small piece of Blood outside the product: one thread, `std.sys.Poll`, and at most 64 KiB waiting in each direction. It copied the raw connection and did not use Blood's web server, which keeps uploads in memory. The program and its test are in commit `6df4e88`, in `proof/`.

## Results

[Run 52394981796](https://github.com/numinosumworks/nekyia/actions/runs/52394981796) on GitHub's machines, Ubuntu 24.04, Blood 0.0.26. The WebSocket was open during the transfers.

| Test | x86-64 | arm64 |
|---|---|---|
| Download of 10 GB | Checksum correct, 19.7 s | Checksum correct, 15.5 s |
| Upload of 10 GB | Checksum correct, 16.8 s | Checksum correct, 15.6 s |
| WebSocket | 600 s, 600 messages, all unchanged | 601 s, 600 messages, all unchanged |
| Name of an encrypted connection | Read. The client got the certificate of the service itself | The same |
| Highest memory use (`VmHWM`), limit 64 MB | 2.3 MB | 1.9 MB |

## What it does not show

- Everything ran on one machine, so nothing is known about a slow or bad network.
- There were few connections at the same time.
- Nothing was encrypted by Blood. Step 4 measures that.

## What we learned

A program that watches a connection it is still making must ignore events of the other side until the connection is there. The first version did not, and closed uploads.
