# Brief for the review of steps 6 and 7

Done on 2026-12-29, see [the result](../reviews/cluster-and-install.md). This was the text for the agent.

Review steps 6 (Kubernetes) and 7 (install, upgrade, rollback, uninstall) of Nekyia. You did not write this code. Nobody answers questions: never ask, decide yourself and write it down.

Work in your own worktree, on your own branch. Do not push, merge, tag, or touch another worktree.

1. Read AGENTS.md, RULES.md, docs/design.md, docs/adr/, docs/plans/first-version.md ("What you never do" counts for you too), docs/plans/step-6-kubernetes.md and docs/plans/step-7-install.md. Do NOT open src/, tools/ or the existing tests yet.
2. Write docs/reviews/cluster-and-install.md with at least ten tests from the design alone for each of the two steps, mostly attempts to break or get around Nekyia. Commit it before you open any code. Examples of what matters: routes, names and labels from a hostile cluster user; a Gateway in the cluster that tries to widen the owner's boundary; leaked cluster tokens or private keys; a release that is changed, mixed or older; links and rights in folders that root writes to while the service user or an agent can change them; a failure in the middle of an upgrade, rollback, restore or uninstall; Traefik that does not come back.
3. Then read src/cluster*.blood, connect, follow, state, install, release, install.sh, tools/make-release.sh, tools/install-test.py and .github/workflows/install.yml. Turn as many of your tests as possible into Blood tests in src/review_install_tests.blood. A test that fails is a finding: leave it failing, never loosen it, and do not repair src/.
4. Write per finding: severity (serious or small), file and line, how to reproduce it, and what you saw. Mark what you only read and did not run. Also say what you checked and found good.

Security findings with a way to exploit them go only into target/review-install-private.md, which is not committed. The committed file only gets a neutral sentence about each.

Limits of this Mac, which the owner is using: one heavy job at a time, run only `blood test src/review_install_tests.blood` and targeted tests, no full suites in parallel, no k3s, at most one container with --memory=1g --cpus=1, no subagents. Before a heavy job run `sysctl kern.memorystatus_vm_pressure_level vm.loadavg`; at level 4, or level 2 with load 8 or more, wait. Stop what you started, and never stop anything else. Never use sudo on the Mac, and when a tool call is refused, do not repeat it or go around it.

Commit in Conventional Commits. At the end, report the branch, the number of tests and the serious findings in one short list.
