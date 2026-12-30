---
name: nekyia-developer
description: Use when changing, testing, reviewing or releasing the code of Nekyia, the homelab gateway written in Blood, or when one of its checks or GitHub workflows fails.
---

# Changing Nekyia

Read `AGENTS.md` first: it has the limits. This skill says where things are and how to prove a change. `docs/design.md` says what Nekyia must do, and `docs/adr/` why.

## Where things are

| Part | Files in `src/` |
|---|---|
| Reading routes from files and the cluster | `read`, `files`, `cluster`, `follow` |
| The boundary, and which route gets a request | `boundary`, `table`, `decide` |
| Traffic | `traffic`, `flow`, `heads`, `hello`, `certificates` |
| Tools, changes and undo | `tools`, `manage`, `expose`, `allow`, `look`, `report`, `changes` |
| Socket and MCP | `socket`, `agents` |
| The running program | `main`, `serve`, `hub`, `keeper` |
| Installing, upgrading and connecting | `install`, `release`, `connect` |

## What must stay true

- **Only `src/boundary.blood` decides what is allowed,** for every source of routes. Do not add a second check elsewhere.
- **The owner is user number 0,** as the system reports it for the connection. Nothing in a request can say who is asking.
- **A request that can be read in two ways is refused,** never passed on or repaired.
- **A private key or cluster token never appears** in an answer, log, report, test result or commit. Tests make their own keys.
- **One thread carries all traffic.** Nothing in `traffic` or `flow` may wait.
- **Every refusal has a fixed code** with a cause and a next step. Changing or removing a code, command, option or JSON field breaks agents, so it needs a new version, as the shared conventions say.

## Making a change

1. Write a test that fails without the change. Tests are in `src/*_tests.blood`.
2. Change the code, and run `blood test FILE` on what you changed.
3. Run `tools/check.sh`. It must exit with 0.
4. Run the tests below that belong to the part you changed.
5. Another agent reviews the change. Never weaken a test to make it pass.

A new error code also goes into `docs/errors.md`. After a change of a tool or command, run `python3 tools/make-docs.py target/nekyia`, and update `skills/nekyia-operator/SKILL.md` and `CHANGELOG.md`.

| Changed part | Test | Where |
|---|---|---|
| Tools and permissions | `python3 tools/agent-test.py target/nekyia`, `python3 tools/review-agent.py target/nekyia` | Any computer |
| Traffic and certificates | `python3 tools/traffic-test.py target/nekyia`, `python3 tools/review-traffic.py target/nekyia` | Any computer. With `10 3600` added, the first one moves 10 GB and takes an hour |
| Following a cluster | `python3 tools/fake-cluster-test.py target/nekyia` | Any computer |
| Cluster and `connect` | `tools/cluster-test.py`, `tools/conformance.sh` | GitHub, with real k3s |
| Installing and upgrading | `tools/make-test-releases.sh`, `tools/install-test.py` | Only a throwaway machine: it changes the system |
| Operator skill | `evals/fresh-agent.md` | A throwaway container |

GitHub runs them on x86-64 and arm64. The workflow files in `.github/workflows` show how each test is started.

## Releasing

Only the owner releases, and only the owner has the signing key.

1. In one pull request, `VERSION` in `src/main.blood` and `CHANGELOG.md` get the new version. The public key is in `src/release.blood` and in `install.sh`. The owner has the other half, and agents never read it.
2. Every workflow that runs for that pull request is green, and the fresh-agent test passed and is saved in `evals/fresh-agent.md`. Then the owner merges it.
3. The owner starts the workflow `release` on `main`. It builds four files without a signature: two processors, each also for older ones. Nothing else is merged until step 5 is done, or the files must be built again.
4. On their own computer, on the newest `main`, the owner downloads them with `tools/fetch-release.sh RUN_ID NEW_FOLDER`. It refuses files from a pull request or another commit.
5. The owner signs them there with OpenSSL 3 or newer: `COMMAND_THAT_SHOWS_THE_KEY | tools/sign-release.sh FOLDER`. The `openssl` of macOS itself is too old. The key never goes to GitHub.
6. The owner tries a signed file on a server for each processor they have, with `sudo sh install.sh --file FILE`. The workflow already started all four programs.
7. The owner publishes a release with the tag `vVERSION`, on the commit that was built, with the four `.release` files and `install.sh`. It must be the latest release and not a pre-release, because `install.sh` downloads from there. Do this soon after merging: until then, the README names a download that does not exist yet.
8. The owner installs it once with the commands from the README.
