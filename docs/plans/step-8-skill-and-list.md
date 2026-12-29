# Step 8: operator skill, documents and the full list

**Goal:** an agent that knows nothing can run Nekyia with only the operator skill, and each point of the design's list has a result.

## Decisions

- **`docs/tools.md` comes from the program** (`tools/make-docs.py`), and `tools/check.sh` fails when it is out of date (A9).
- **The skills point to `docs/tools.md` and `docs/errors.md`** instead of repeating them.
- **The fresh-agent test** has its own machine and check, `tools/fresh-agent.py`. The three planted faults are a service that is off, a route to the wrong port, and a route file that names another service. The agent also gets one task that it cannot do, because only the owner can allow the name.
- **The README** says how to install, and that there is no release yet.

## Tasks

1. `docs/tools.md` and `docs/errors.md`: done
2. `tools/fresh-agent.py` and `evals/fresh-agent.md`. Test: the check fails with the faults and passes after a scripted repair: done
3. `skills/nekyia-operator/`, `skills/nekyia-developer/` and `CHANGELOG.md`: blocked, see the progress file
4. The fresh-agent test itself: needs task 3
5. The last run of all tests on the final code, and the text of the pull request

## End check

Each point under "Testing and when it is done" in the design has a command and a result in the progress file.
