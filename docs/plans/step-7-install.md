# Step 7: install, upgrade, rollback, uninstall

**Goal:** one command installs Nekyia as a system service. `upgrade`, `rollback`, `uninstall`, `backup` and `restore` work on a clean machine for each processor, also when the new version is broken.

## Decisions

- **A release is one file:** six lines of text, and then the program. The lines name the version, the processor, and the size and checksum of the program, and the sixth is an Ed25519 signature of the first five. So a signature for one version or processor never fits another, no archive has to be unpacked, and `--file PATH` needs one path.

  ```
  nekyia release 1
  version 0.2.0
  processor arm64
  size 3487016
  sha256 …
  signature …
  ```

- **The public key is part of the program** (`RELEASE_KEY` in `src/release.blood`) and of `install.sh`. Both are empty until the owner makes the real key, and then nothing can be installed. `tools/make-release.sh` refuses a key that does not belong to them. Tests put a throwaway key into a copy of the source.
- **`install.sh` checks before it runs anything:** the system, the processor, the signature with `openssl`, and the checksum. Then it starts the checked program with `install`. It can also take a file that is already there: `--file PATH`.
- **The rest is part of the program:** `install` makes the user and the group `nekyia`, the folders, `/usr/local/bin/nekyia` and `/etc/systemd/system/nekyia.service`. It refuses when another program listens on port 80 or 443, and says who has to run `connect` when Traefik of k3s has them.
- **The service** runs as the user `nekyia`, with the one right to open ports below 1024. The system keeps the rest of the server read-only for it (BL3), and starts it again after a crash, at most three times an hour.
- **`upgrade` and `rollback`** show a preview and need `--confirm`, like the other commands of the owner. The order: check the file, try the new program with `version`, copy the state, change the program, restart, check. Healthy means: it answers within 30 seconds with the new version, has every port open that was open before, and serves at least as many routes. Otherwise the old program and the old state come back, and the answer is `UPGRADE_FAILED`.
- **An older version is refused** by `upgrade`. `rollback` goes back to the one version before, and keeps the state of today, so that names the owner took away do not come back.
- **`uninstall`** stops the service first, so the ports are free, then removes the account from the cluster and turns Traefik on again if Nekyia turned it off (U6). The data and `/etc/nekyia` stay, unless `--with-data` is given.
- **`backup FOLDER`** copies the state and the route files into one new folder. The cluster token and private keys are left out and named in the answer. `restore FOLDER` puts them back, with the same health check as an upgrade.
- **During the emergency stop,** `upgrade`, `rollback` and `restore` are refused (G5). `uninstall` and `backup` work.
- **Older processors (BL5):** `make-release.sh --older` builds for them. The program is tried before it is used, so a wrong one is refused.

## Tasks

1. `src/release.blood`: read and check a release. Tests: another key, another version, a changed byte, a cut file, no key
2. `src/install.blood`: the commands above
3. `tools/make-release.sh` and `install.sh`
4. `tools/install-test.py`: everything on a machine with systemd, with a release that is broken on purpose in three ways: it does not start, it does not answer, and it answers but serves nothing
5. Workflow `install`: GitHub's machines for both processors, with k3s, and containers with Debian 12, Debian 13, Ubuntu 24.04 and Ubuntu 26.04

## End check

The workflow `install` passes on x86-64 and arm64.
