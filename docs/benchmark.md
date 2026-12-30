# Benchmark

Nekyia next to five other gateways: size, memory, processor time, speed and delay. Measured on 2026-12-30 with Blood 0.0.28 and commit `3151923`, once on x86-64 and once on arm64, in [GitHub run 52736756807](https://github.com/numinosumworks/nekyia/actions/runs/52736756807).

## In short

- **Memory:** Nekyia uses the least of the six, 6 MB when idle and 13 to 14 MB with 500 waiting visitors. nginx comes next with 10 and 23 MB.
- **Size:** the program has about 4 MB. Only the one of nginx is smaller, but it also needs shared libraries.
- **Many requests:** nginx and HAProxy handle 3.2 to 4.4 times as many HTTP requests as Nekyia, and 2 to 3 times as many over HTTPS. Traefik and Envoy were faster than Nekyia on x86-64 and slower on arm64. Caddy was about as fast on x86-64 and slower on arm64.
- **New HTTPS connections:** Nekyia made the most each second on both. [One possible reason](#what-this-does-not-show) is that it does less work for them.
- **Delay:** at 1000 requests each second, 99% of the answers took less than 1 ms with every gateway.
- **Blood 0.0.28:** no clear change in speed since [the run with 0.0.26](https://github.com/numinosumworks/nekyia/actions/runs/52522386197) the day before. Nekyia still handles about 24% of the HTTP requests of nginx. The program and its memory grew by about 0.1 MB.

A home network rarely needs more than a few hundred requests each second, and every gateway here can do that.

## How it was measured

- **Machines:** GitHub's `ubuntu-24.04` machines with 4 processors: an AMD EPYC 9V74 on x86-64 and an Arm Neoverse-N2 on arm64.
- **Versions:** Traefik 3.8.3, Caddy 2.11.9, nginx 1.30.9, HAProxy 3.5.2, Envoy 1.40.2, and Nekyia 0.1.0 before its release.
- **Places:** the gateway has one processor for itself and 1 GB of memory, and the service behind it another one. The two others make the requests. Everything runs on one machine.
- **Service:** nginx, which answers with 1 kB of text or a file of 2 GB.
- **Requests:** [oha](https://github.com/hatoo/oha) 1.17.0 with 64 visitors for 10 seconds, after 2 seconds to warm up. The delay is measured at a fixed 1000 requests each second.
- **Memory:** what the processes of the gateway use (PSS), with shared memory counted once.
- **Order:** one gateway at a time, in another order each round.
- **Settings:** HTTP/1.1 everywhere, one thread where that can be set, no access log, and otherwise mostly the defaults. nginx keeps connections to the service open, because that is a setting there.

Everything is in [`tools/benchmark.py`](../tools/benchmark.py), with the settings of each gateway. It changes settings of the network, so run it only on a throwaway machine.

## What this does not show

- **Small differences mean nothing.** GitHub's machines are shared and differ, also with the same processor: nginx handled 30,000 HTTP requests each second on the EPYC 9V74 one day and 39,153 the next. Compare only inside one table.
- **HTTP/2 and HTTP/3 are missing**, because Nekyia has neither. The others normally use HTTP/2 for HTTPS, and a browser can be faster with it.
- **The encryption is not the same.** Nekyia offers only the classic key exchanges X25519, P-256 and P-384. The others can also have used a newer one that protects against quantum computers and costs more time. Which one each connection used was not measured, so the lead of Nekyia with new HTTPS connections can come from this.
- **The encryption of Nekyia is not audited**, and that of the others has been in use for years. Speed says nothing about safety.
- **Features are not compared.** The others can do far more, such as balancing load with health checks, getting certificates themselves, and plugins.
- **Some results are not explained**, such as why Nekyia is a little faster over HTTPS than over HTTP, and why Envoy and Traefik were so slow on the Neoverse-N2.

## All results

Every number is the middle one of three rounds. No request in any round went without a good answer. Nekyia has no container image, because it is installed as a program.

### AMD EPYC 9V74, x86-64

| | Nekyia | Traefik | Caddy | nginx | HAProxy | Envoy |
|---|---:|---:|---:|---:|---:|---:|
| Program (MB) | 4.3 | 217.4 | 50.9 | 1.7 | 34.0 | 106.9 |
| Program, packed with gzip (MB) | 2.1 | 58.7 | 17.6 | 0.7 | 16.0 | 36.7 |
| Its container image, unpacked (MB) | – | 227 | 65 | 163 | 118 | 122 |
| Start until the first answer (ms) | 50 | 260 | 100 | 70 | 90 | 100 |
| Memory, idle (MB) | 6.4 | 110.7 | 47.0 | 10.4 | 36.1 | 70.1 |
| Memory, 500 visitors waiting on HTTPS (MB) | 13.8 | 134.4 | 67.2 | 23.4 | 48.6 | 80.8 |
| Highest memory under load, HTTPS (MB) | 8.7 | 148.0 | 63.7 | 23.5 | 48.6 | 80.9 |
| Memory, idle, 501 routes (MB) | 11.5 | 131.6 | 68.9 | 34.6 | 41.2 | 74.4 |
| HTTP (requests/s) | 9,465 | 12,338 | 9,791 | 39,153 | 41,245 | 17,755 |
| HTTPS (requests/s) | 9,905 | 11,388 | 9,223 | 29,876 | 28,664 | 16,673 |
| HTTP, 501 routes (requests/s) | 9,684 | 10,125 | 5,112 | 38,639 | 41,189 | 17,533 |
| HTTP, new connection each time (requests/s) | 8,644 | 7,651 | 5,621 | 19,436 | 8,951 | 11,823 |
| HTTPS, new connection each time (requests/s) | 4,387 | 2,313 | 2,078 | 2,304 | 1,737 | 3,555 |
| Processor time, HTTP (µs/request) | 106 | 81 | 102 | 25 | 24 | 56 |
| Processor time, HTTPS (µs/request) | 101 | 88 | 108 | 33 | 35 | 60 |
| Delay at 1000 requests/s, half of all below (ms) | 0.18 | 0.16 | 0.18 | 0.09 | 0.10 | 0.20 |
| Delay at 1000 requests/s, 99% below (ms) | 0.40 | 0.77 | 0.72 | 0.47 | 0.35 | 0.50 |
| Large download, HTTP (MB/s) | 1,396 | 1,569 | 1,513 | 1,089 | 1,310 | 2,345 |
| Large download, HTTPS (MB/s) | 931 | 873 | 824 | 869 | 930 | 1,178 |
| Processor time, HTTPS download (s/GB) | 1.07 | 1.14 | 1.21 | 1.15 | 1.07 | 0.84 |

Directly to the service, without a gateway: 118,029 requests/s, 27,913 with a new connection each time, 4,346 MB/s.

### Arm Neoverse-N2, arm64

| | Nekyia | Traefik | Caddy | nginx | HAProxy | Envoy |
|---|---:|---:|---:|---:|---:|---:|
| Program (MB) | 3.7 | 197.3 | 47.3 | 1.7 | 34.4 | 103.8 |
| Program, packed with gzip (MB) | 2.0 | 52.1 | 15.9 | 0.7 | 15.9 | 34.9 |
| Its container image, unpacked (MB) | – | 207 | 63 | 183 | 141 | 130 |
| Start until the first answer (ms) | 30 | 170 | 60 | 50 | 70 | 70 |
| Memory, idle (MB) | 5.6 | 106.0 | 44.5 | 10.1 | 34.7 | 67.9 |
| Memory, 500 visitors waiting on HTTPS (MB) | 13.1 | 130.8 | 65.4 | 22.9 | 47.0 | 78.7 |
| Highest memory under load, HTTPS (MB) | 8.4 | 142.1 | 61.4 | 22.9 | 47.0 | 78.9 |
| Memory, idle, 501 routes (MB) | 10.8 | 126.3 | 66.2 | 34.5 | 39.9 | 72.2 |
| HTTP (requests/s) | 13,161 | 10,485 | 9,036 | 54,759 | 42,569 | 10,841 |
| HTTPS (requests/s) | 13,256 | 9,714 | 8,631 | 31,747 | 27,058 | 9,705 |
| HTTP, 501 routes (requests/s) | 11,594 | 7,615 | 5,255 | 50,470 | 44,180 | 10,652 |
| HTTP, new connection each time (requests/s) | 12,188 | 6,720 | 5,261 | 30,135 | 10,263 | 7,488 |
| HTTPS, new connection each time (requests/s) | 4,973 | 2,057 | 1,912 | 1,906 | 1,343 | 2,734 |
| Processor time, HTTP (µs/request) | 76 | 95 | 111 | 18 | 23 | 92 |
| Processor time, HTTPS (µs/request) | 75 | 103 | 115 | 31 | 37 | 103 |
| Delay at 1000 requests/s, half of all below (ms) | 0.20 | 0.19 | 0.22 | 0.10 | 0.11 | 0.28 |
| Delay at 1000 requests/s, 99% below (ms) | 0.35 | 0.57 | 0.70 | 0.49 | 0.40 | 0.46 |
| Large download, HTTP (MB/s) | 1,778 | 2,063 | 1,650 | 1,996 | 1,797 | 2,233 |
| Large download, HTTPS (MB/s) | 1,118 | 1,030 | 968 | 802 | 747 | 784 |
| Processor time, HTTPS download (s/GB) | 0.89 | 0.97 | 1.03 | 1.24 | 1.34 | 1.28 |

Directly to the service, without a gateway: 139,327 requests/s, 41,597 with a new connection each time, 5,798 MB/s.
