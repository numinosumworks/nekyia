# Official Gateway API tests

Nekyia passes the core of the profiles `GATEWAY-HTTP` and `GATEWAY-TLS` of the [Gateway API](https://gateway-api.sigs.k8s.io/) 1.7.1: 50 tests ran and 0 failed, on x86-64 and on arm64, with k3s 1.37.4.

| | |
|---|---|
| Result | [x86-64](v1.7.1-x86_64.yaml), [arm64](v1.7.1-arm64.yaml) |
| Date and commit | 2026-12-29, `1fa66ca` |
| Run | [GitHub 52413756164](https://github.com/numinosumworks/nekyia/actions/runs/52413756164) |
| Repeat it | `tools/conformance.sh RESULT_FILE`, as root on a throwaway machine with k3s and without Traefik |

121 other tests were skipped. They are for features that Nekyia does not have or does not claim.

Two things differ from a normal installation. The boundary allows every name, because the tests bring their own names. And because Nekyia cannot read Secrets, `tools/copy-certificates.py` copies the certificates of the tests into its folder.
