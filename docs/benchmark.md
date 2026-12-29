# Benchmark

Nekyia next to five other gateways: size, memory, processor time, speed and delay. Measured on 2026-12-29 with commit `c78af7e`, twice on x86-64 and twice on arm64, in [GitHub run 52522386197](https://github.com/numinosumworks/nekyia/actions/runs/52522386197), attempts 1 and 2.

## In short

- **Memory:** Nekyia uses the least of the six, 6 MB when idle and 13 to 14 MB with 500 waiting visitors. nginx comes next with 10 and 23 MB.
- **Size:** the program has about 4 MB. Only the one of nginx is smaller, but it also needs shared libraries.
- **Many requests:** nginx and HAProxy handle 3 to 4.5 times as many HTTP requests as Nekyia, and 2 to 3.3 times as many over HTTPS. Traefik and Envoy were faster than Nekyia over HTTP on three of the four processors. Caddy was faster on x86-64 and slower on arm64.
- **New HTTPS connections:** Nekyia made the most each second on all four. [One possible reason](#what-this-does-not-show) is that it does less work for them.
- **Delay:** at 1000 requests each second, 99% of the answers took less than 1 ms with every gateway.

A home network rarely needs more than a few hundred requests each second, and every gateway here can do that.

## Speed on the four processors

**HTTP (requests/s)**

| Processor | Nekyia | Traefik | Caddy | nginx | HAProxy | Envoy |
|---|---:|---:|---:|---:|---:|---:|
| AMD EPYC 9V74, x86-64 | 7,074 | 9,960 | 7,836 | 30,000 | 31,678 | 13,719 |
| AMD EPYC 9V45, x86-64 | 11,982 | 18,724 | 14,068 | 48,427 | 50,849 | 27,541 |
| Arm Neoverse-N2, arm64 | 11,925 | 9,081 | 8,066 | 49,556 | 38,010 | 9,094 |
| Arm Neoverse-V3, arm64 | 21,771 | 23,916 | 18,380 | 76,589 | 69,802 | 30,458 |

**HTTPS (requests/s)**

| Processor | Nekyia | Traefik | Caddy | nginx | HAProxy | Envoy |
|---|---:|---:|---:|---:|---:|---:|
| AMD EPYC 9V74, x86-64 | 7,527 | 9,350 | 7,431 | 23,139 | 21,802 | 12,726 |
| AMD EPYC 9V45, x86-64 | 12,467 | 17,811 | 13,368 | 40,910 | 38,401 | 26,856 |
| Arm Neoverse-N2, arm64 | 12,306 | 8,303 | 7,373 | 29,960 | 24,082 | 8,426 |
| Arm Neoverse-V3, arm64 | 22,550 | 22,793 | 17,469 | 59,989 | 52,542 | 28,922 |

**HTTPS, new connection each time (requests/s)**

| Processor | Nekyia | Traefik | Caddy | nginx | HAProxy | Envoy |
|---|---:|---:|---:|---:|---:|---:|
| AMD EPYC 9V74, x86-64 | 3,396 | 1,735 | 1,637 | 1,748 | 1,310 | 2,760 |
| AMD EPYC 9V45, x86-64 | 5,577 | 3,214 | 2,823 | 3,271 | 2,365 | 4,644 |
| Arm Neoverse-N2, arm64 | 4,595 | 1,859 | 1,699 | 1,765 | 1,193 | 2,472 |
| Arm Neoverse-V3, arm64 | 6,896 | 3,311 | 3,029 | 4,052 | 3,270 | 5,097 |

## How it was measured

- **Machines:** GitHub's `ubuntu-24.04` machines with 4 processors, and a different processor in each of the four runs.
- **Versions:** Traefik 3.8.3, Caddy 2.11.9, nginx 1.30.9, HAProxy 3.5.2, Envoy 1.40.2, and Nekyia 0.1.0 before its release.
- **Places:** the gateway has one processor for itself and 1 GB of memory, and the service behind it another one. The two others make the requests. Everything runs on one machine.
- **Service:** nginx, which answers with 1 kB of text or a file of 2 GB.
- **Requests:** [oha](https://github.com/hatoo/oha) 1.17.0 with 64 visitors for 10 seconds, after 2 seconds to warm up. The delay is measured at a fixed 1000 requests each second.
- **Memory:** what the processes of the gateway use (PSS), with shared memory counted once.
- **Order:** one gateway at a time, in another order each round.
- **Settings:** HTTP/1.1 everywhere, one thread where that can be set, no access log, and otherwise mostly the defaults. nginx keeps connections to the service open, because that is a setting there.

Everything is in [`tools/benchmark.py`](../tools/benchmark.py), with the settings of each gateway. It changes settings of the network, so run it only on a throwaway machine.

## What this does not show

- **Small differences mean nothing.** GitHub's machines are shared and differ. Envoy was more than three times as fast on one arm64 processor as on the other, and Nekyia less than twice. Compare only inside one row or one table.
- **HTTP/2 and HTTP/3 are missing**, because Nekyia has neither. The others normally use HTTP/2 for HTTPS, and a browser can be faster with it.
- **The encryption is not the same.** Nekyia offers only the classic key exchanges X25519 and P-256. The others can also have used a newer one that protects against quantum computers and costs more time. Which one each connection used was not measured, so the lead of Nekyia with new HTTPS connections can come from this.
- **The encryption of Nekyia is not audited**, and that of the others has been in use for years. Speed says nothing about safety.
- **Features are not compared.** The others can do far more, such as balancing load with health checks, getting certificates themselves, and plugins.
- **Some results are not explained**, such as why Nekyia is a little faster over HTTPS than over HTTP, and why Envoy and Traefik were so slow on the Neoverse-N2.

## All results

Every number is the middle one of three rounds. No request in any round went without a good answer. Nekyia has no container image, because it is installed as a program.

### AMD EPYC 9V74, x86-64

| | Nekyia | Traefik | Caddy | nginx | HAProxy | Envoy |
|---|---:|---:|---:|---:|---:|---:|
| Program (MB) | 4.2 | 217.4 | 50.9 | 1.7 | 34.0 | 106.9 |
| Program, packed with gzip (MB) | 2.1 | 58.7 | 17.6 | 0.7 | 16.0 | 36.7 |
| Its container image, unpacked (MB) | – | 227 | 65 | 163 | 118 | 122 |
| Start until the first answer (ms) | 60 | 280 | 90 | 80 | 110 | 110 |
| Memory, idle (MB) | 6.3 | 112.8 | 47.1 | 10.3 | 36.0 | 70.2 |
| Memory, 500 visitors waiting on HTTPS (MB) | 13.7 | 133.7 | 67.5 | 23.1 | 48.2 | 81.0 |
| Highest memory under load, HTTPS (MB) | 8.6 | 148.3 | 63.4 | 23.1 | 48.3 | 81.1 |
| Memory, idle, 501 routes (MB) | 11.4 | 132.0 | 69.2 | 34.5 | 41.1 | 74.0 |
| HTTP (requests/s) | 7,074 | 9,960 | 7,836 | 30,000 | 31,678 | 13,719 |
| HTTPS (requests/s) | 7,527 | 9,350 | 7,431 | 23,139 | 21,802 | 12,726 |
| HTTP, 501 routes (requests/s) | 7,467 | 7,626 | 3,738 | 30,272 | 31,608 | 13,681 |
| HTTP, new connection each time (requests/s) | 6,584 | 6,000 | 4,464 | 14,919 | 6,856 | 8,999 |
| HTTPS, new connection each time (requests/s) | 3,396 | 1,735 | 1,637 | 1,748 | 1,310 | 2,760 |
| Processor time, HTTP (µs/request) | 141 | 100 | 128 | 33 | 31 | 73 |
| Processor time, HTTPS (µs/request) | 132 | 107 | 134 | 43 | 46 | 78 |
| Delay at 1000 requests/s, half of all below (ms) | 0.23 | 0.21 | 0.25 | 0.11 | 0.13 | 0.26 |
| Delay at 1000 requests/s, 99% below (ms) | 0.66 | 0.83 | 0.94 | 0.74 | 0.78 | 0.90 |
| Large download, HTTP (MB/s) | 1,067 | 1,234 | 1,170 | 865 | 871 | 1,760 |
| Large download, HTTPS (MB/s) | 753 | 679 | 635 | 593 | 586 | 1,149 |
| Processor time, HTTPS download (s/GB) | 1.33 | 1.47 | 1.57 | 1.68 | 1.71 | 0.71 |

Directly to the service, without a gateway: 91,454 requests/s, 21,551 with a new connection each time, 3,468 MB/s.

### AMD EPYC 9V45, x86-64

| | Nekyia | Traefik | Caddy | nginx | HAProxy | Envoy |
|---|---:|---:|---:|---:|---:|---:|
| Program (MB) | 4.2 | 217.4 | 50.9 | 1.7 | 34.0 | 106.9 |
| Program, packed with gzip (MB) | 2.1 | 58.7 | 17.6 | 0.7 | 16.0 | 36.7 |
| Its container image, unpacked (MB) | – | 227 | 65 | 163 | 118 | 122 |
| Start until the first answer (ms) | 40 | 240 | 60 | 60 | 80 | 80 |
| Memory, idle (MB) | 6.3 | 112.3 | 47.3 | 10.4 | 35.9 | 70.0 |
| Memory, 500 visitors waiting on HTTPS (MB) | 13.7 | 135.7 | 68.0 | 23.4 | 48.4 | 80.9 |
| Highest memory under load, HTTPS (MB) | 8.5 | 146.8 | 63.4 | 23.5 | 48.4 | 81.0 |
| Memory, idle, 501 routes (MB) | 11.4 | 134.1 | 68.9 | 34.4 | 41.0 | 74.3 |
| HTTP (requests/s) | 11,982 | 18,724 | 14,068 | 48,427 | 50,849 | 27,541 |
| HTTPS (requests/s) | 12,467 | 17,811 | 13,368 | 40,910 | 38,401 | 26,856 |
| HTTP, 501 routes (requests/s) | 11,739 | 14,023 | 8,284 | 49,665 | 50,346 | 26,606 |
| HTTP, new connection each time (requests/s) | 10,555 | 11,149 | 7,913 | 25,349 | 11,420 | 14,769 |
| HTTPS, new connection each time (requests/s) | 5,577 | 3,214 | 2,823 | 3,271 | 2,365 | 4,644 |
| Processor time, HTTP (µs/request) | 83 | 53 | 71 | 21 | 20 | 36 |
| Processor time, HTTPS (µs/request) | 80 | 56 | 75 | 24 | 26 | 37 |
| Delay at 1000 requests/s, half of all below (ms) | 0.13 | 0.10 | 0.12 | 0.07 | 0.08 | 0.11 |
| Delay at 1000 requests/s, 99% below (ms) | 0.54 | 0.73 | 0.73 | 0.52 | 0.69 | 0.65 |
| Large download, HTTP (MB/s) | 1,801 | 2,331 | 1,996 | 1,551 | 1,613 | 3,249 |
| Large download, HTTPS (MB/s) | 1,225 | 1,095 | 1,000 | 1,210 | 1,086 | 1,519 |
| Processor time, HTTPS download (s/GB) | 0.81 | 0.91 | 1.00 | 0.82 | 0.92 | 0.66 |

Directly to the service, without a gateway: 121,594 requests/s, 32,690 with a new connection each time, 5,880 MB/s.

### Arm Neoverse-N2, arm64

| | Nekyia | Traefik | Caddy | nginx | HAProxy | Envoy |
|---|---:|---:|---:|---:|---:|---:|
| Program (MB) | 3.6 | 197.3 | 47.3 | 1.7 | 34.4 | 103.8 |
| Program, packed with gzip (MB) | 2.0 | 52.1 | 15.9 | 0.7 | 15.9 | 34.9 |
| Its container image, unpacked (MB) | – | 207 | 63 | 183 | 141 | 130 |
| Start until the first answer (ms) | 40 | 210 | 60 | 70 | 90 | 80 |
| Memory, idle (MB) | 5.6 | 106.8 | 44.7 | 10.1 | 34.7 | 68.0 |
| Memory, 500 visitors waiting on HTTPS (MB) | 13.0 | 131.9 | 65.4 | 22.9 | 47.0 | 78.8 |
| Highest memory under load, HTTPS (MB) | 8.0 | 143.9 | 61.4 | 22.9 | 47.0 | 78.9 |
| Memory, idle, 501 routes (MB) | 10.7 | 129.9 | 66.0 | 34.5 | 39.9 | 72.2 |
| HTTP (requests/s) | 11,925 | 9,081 | 8,066 | 49,556 | 38,010 | 9,094 |
| HTTPS (requests/s) | 12,306 | 8,303 | 7,373 | 29,960 | 24,082 | 8,426 |
| HTTP, 501 routes (requests/s) | 10,803 | 6,388 | 4,427 | 47,796 | 39,758 | 9,146 |
| HTTP, new connection each time (requests/s) | 11,330 | 5,838 | 4,637 | 28,726 | 9,091 | 6,644 |
| HTTPS, new connection each time (requests/s) | 4,595 | 1,859 | 1,699 | 1,765 | 1,193 | 2,472 |
| Processor time, HTTP (µs/request) | 84 | 110 | 124 | 20 | 26 | 110 |
| Processor time, HTTPS (µs/request) | 81 | 120 | 135 | 33 | 41 | 118 |
| Delay at 1000 requests/s, half of all below (ms) | 0.22 | 0.23 | 0.25 | 0.11 | 0.13 | 0.31 |
| Delay at 1000 requests/s, 99% below (ms) | 0.39 | 0.62 | 0.76 | 0.59 | 0.70 | 0.56 |
| Large download, HTTP (MB/s) | 1,624 | 2,015 | 1,759 | 1,914 | 1,783 | 2,061 |
| Large download, HTTPS (MB/s) | 1,029 | 994 | 968 | 819 | 680 | 772 |
| Processor time, HTTPS download (s/GB) | 0.97 | 1.00 | 1.03 | 1.22 | 1.47 | 1.29 |

Directly to the service, without a gateway: 138,954 requests/s, 39,024 with a new connection each time, 5,677 MB/s.

### Arm Neoverse-V3, arm64

| | Nekyia | Traefik | Caddy | nginx | HAProxy | Envoy |
|---|---:|---:|---:|---:|---:|---:|
| Program (MB) | 3.6 | 197.3 | 47.3 | 1.7 | 34.4 | 103.8 |
| Program, packed with gzip (MB) | 2.0 | 52.1 | 15.9 | 0.7 | 15.9 | 34.9 |
| Its container image, unpacked (MB) | – | 207 | 63 | 183 | 141 | 130 |
| Start until the first answer (ms) | 30 | 160 | 50 | 40 | 60 | 50 |
| Memory, idle (MB) | 5.5 | 105.7 | 44.7 | 10.1 | 34.7 | 67.9 |
| Memory, 500 visitors waiting on HTTPS (MB) | 13.0 | 131.8 | 64.2 | 22.9 | 47.0 | 78.7 |
| Highest memory under load, HTTPS (MB) | 8.1 | 142.7 | 60.7 | 22.9 | 47.0 | 78.9 |
| Memory, idle, 501 routes (MB) | 10.7 | 129.3 | 66.6 | 34.5 | 39.9 | 72.2 |
| HTTP (requests/s) | 21,771 | 23,916 | 18,380 | 76,589 | 69,802 | 30,458 |
| HTTPS (requests/s) | 22,550 | 22,793 | 17,469 | 59,989 | 52,542 | 28,922 |
| HTTP, 501 routes (requests/s) | 21,542 | 17,941 | 10,536 | 76,005 | 70,007 | 30,560 |
| HTTP, new connection each time (requests/s) | 18,978 | 14,481 | 10,631 | 43,869 | 21,799 | 19,301 |
| HTTPS, new connection each time (requests/s) | 6,896 | 3,311 | 3,029 | 4,052 | 3,270 | 5,097 |
| Processor time, HTTP (µs/request) | 46 | 42 | 54 | 13 | 14 | 33 |
| Processor time, HTTPS (µs/request) | 44 | 44 | 57 | 17 | 19 | 34 |
| Delay at 1000 requests/s, half of all below (ms) | 0.08 | 0.07 | 0.08 | 0.05 | 0.05 | 0.07 |
| Delay at 1000 requests/s, 99% below (ms) | 0.13 | 0.22 | 0.31 | 0.13 | 0.18 | 0.13 |
| Large download, HTTP (MB/s) | 2,649 | 3,126 | 3,176 | 2,741 | 2,574 | 4,171 |
| Large download, HTTPS (MB/s) | 1,432 | 1,388 | 1,330 | 1,227 | 1,281 | 1,840 |
| Processor time, HTTPS download (s/GB) | 0.70 | 0.72 | 0.75 | 0.81 | 0.78 | 0.52 |

Directly to the service, without a gateway: 168,263 requests/s, 68,846 with a new connection each time, 8,078 MB/s.
