# Review of the release scripts

2026-12-30 · a second agent, which did not write the code

Reviewed: the branch `build/first-release` at commit `1a99e23`, compared with `origin/main`. "Seen" means that it was run with a throwaway key. "Read" means that it follows from the text only.

**Nothing serious was found.** Nobody without the key can make a file that `install.sh` or `upgrade` accepts as a release, and in normal use the key does not leak. Six smaller points follow. Findings 1, 2 and 3 are best repaired before the first release, because they touch the steps that the owner does by hand.

## Verdicts

| Question | Verdict |
|---|---|
| 1. Can somebody without the key get a changed program signed or installed? | **Not with these scripts, if the owner follows the steps.** A changed file, another version and another key are refused. `tools/fetch-release.sh` refuses the wrong run. Two limits remain: signing trusts the folder it gets (finding 5), and the first installation trusts GitHub (finding 6) |
| 2. Can the key leak? | **Not in normal use.** It was in no argument, environment, output or error message, and no command writes it to a file. Two unusual situations are in finding 4. GitHub never gets it |
| 3. Do the scripts and the two readers agree? | **Yes, for every file that the scripts make.** `install.sh` is less strict with strange input, without harm (finding 7). The two public keys are equal |
| 4. Do the scripts work on macOS, Debian and Ubuntu, and when a step fails? | **They work,** with OpenSSL 3 or newer. After a failure a partial or old `.release` file can stay behind. Both readers refuse a partial one, but its name looks good (finding 1) |
| 5. Are the steps in the skill complete and in the right order? | **Almost.** The order of the first steps is wrong, and a few things are missing (finding 3) |

## Findings

**1. After a failure, a `.release` file can stay that is not the result (low, seen).** `tools/sign-release.sh` writes directly to the final name.

- When the disk is full, a partial `NAME.release` stays. The script does stop with an error.
- When a file is refused, a `NAME.release` from an earlier time stays next to it.
- When `openssl base64` fails, the script still says `ok` and ends with 0, and the file has an empty signature. This was forced with a pretend `openssl`, and is unlikely in practice.

The readers refuse the first and the third file. The second one has a right signature, but is not from this run. Repair: remove old `.release` files first, write to another name, check the finished file, and only then rename it.

**2. Nothing checks that all four files are there (low, seen).** `tools/fetch-release.sh` says `ok` when the two files for older processors are missing. When the second download fails, it stops with an error, but the folder stays with half of the files. `tools/sign-release.sh` then signs that half and says `ok`. It also signs a file with an unknown processor in its name. Repair: both scripts ask for exactly the four known names.

**3. The steps in the skill need small changes (low, read).**

- Step 1 asks for green workflows on the commit, but step 2 then changes the version and so makes a new commit. Steps 2 and 3 belong before step 1.
- Most workflows run only for a pull request that touches certain files. "All workflows are green on the commit" is therefore never literally true for the commit on `main`. The step should say which ones count, and where.
- Nothing may be merged between building and downloading, or `tools/fetch-release.sh` refuses the run and the files must be built again. That is safe, but the step does not say it.
- The owner's Mac needs OpenSSL 3 or newer. With the `openssl` of macOS itself, the script stops with "standard input has no key", which points the wrong way.
- Step 6 tries one file. The other processor and the files for older ones are not tried after signing.
- Step 7 does not say that the release must be marked as the latest and not as a pre-release, because `install.sh` downloads from `releases/latest`. A last step is missing: install once with the command from the README.
- From merging until publishing, the README describes a download that does not exist yet.

**4. Two unusual situations show the key on the owner's own computer (low, seen).** Neither can be caused from outside.

- When the owner's shell already exports a variable with the name `key`, the script's variable is exported too. The key is then in the environment of each program that the script starts. `unset key` before `key=$(cat)` repairs it.
- `sh -x tools/sign-release.sh` prints the key. A `set +x` at the start repairs it.

**5. Signing trusts the folder (information, seen and read).** `tools/sign-release.sh` says so itself. It compares each file with its own head, the version, and the processor in the name. It cannot see that a consistent file was put there after the download, for which somebody must already be able to write on the owner's computer. The workflow prints the checksum of each program, so the owner can compare it before signing.

The signed text also does not say whether a file is the normal one or the one for older processors. Two files with swapped names are signed. Both programs are real ones of the same version, so this can only give a server the wrong one of the two.

**6. The first installation depends on GitHub (information, read).** The signature protects the release file and every upgrade. The first download of `install.sh` is protected by GitHub and HTTPS, as with most installers. The details went to the owner.

**7. `install.sh` is less strict than `src/release.blood` (information, seen).** Of 28 files, 11 got another answer.

- With the right signature, `install.sh` also accepts a space, a tab or `\r` around it, a space inside it, and other unused bits at its end. The signed text and the program are the same, so this gives nobody anything.
- `install.sh` does not look at the version or the size. A wrong one was accepted only when the key had signed it, and the scripts never sign such a file. The checksum still covers the program.
- One difference is only a matter of place: `upgrade` checks the processor after `read_release`.

## What holds

| Checked | Result |
|---|---|
| Public key in `install.sh` and `src/release.blood` | The same 32 bytes (seen) |
| A run of a pull request, of another branch, another commit or another workflow, or one that failed or did not finish | Refused by `tools/fetch-release.sh`, with pretend programs for `git` and `gh` (seen) |
| A checkout with changes, or that is not the newest `main` | Refused (seen) |
| The workflow | It may only read, has no secrets and uses no cache. Blood is fixed by checksum, and the packages by the lock file (read). Both actions are fixed to the commits of their tags (seen) |
| Files of a pull request | The run for this pull request passed on x86-64 and had no files to download (seen) |
| An older version | Refused by `upgrade` (read). `install.sh` changes nothing where Nekyia is installed (read). `tools/sign-release.sh` compares the version with the one in `main` (read) |
| A program with one byte more, less or changed, a changed head, a missing or short signature | Refused by both readers (seen) |
| A file that is changed while it is signed | The script works on its own copy, so what it checked is what it signs (read) |
| A wrong or empty key | Refused, and the message does not show it (seen) |
| Programs with line breaks and zero bytes | Come out of signing and reading unchanged (seen) |

Signing worked in `sh`, `dash` and `bash` on macOS with OpenSSL 4.1.1, and in containers with Debian 13 (3.5.10) and Ubuntu 26.04 (3.5.5). On all three systems, the checks of `install.sh` gave the same answers.

## The test

`tools/review-release.sh` shows findings 1 and 2, and ends with 1 while they are there. It ran on macOS and in the container with Debian 13. With a repaired copy of the scripts it ended with 0. The failure of `openssl base64` and finding 4 need a pretend `openssl`, which the assignment did not allow in the script. They were seen by hand.

## Not checked

- `tools/make-release.sh`, `tools/make-test-releases.sh` and Nekyia itself were read but not run, because Nekyia may not be built here. `src/release.blood` was built alone in a small program.
- `install.sh` was not run as a whole. Only its lines that check the release were, taken from the file.
- Debian 12 and Ubuntu 24.04, which have OpenSSL 3.0, were not tried here.
- The real `gh` with a real run, and the workflow started by hand. When this was written, the workflow `install` and the arm64 part of `release` were still running for this commit.
- The real key, the password manager and its command, as agreed.
- Who may write to the repository, and how the owner's account is protected.
- Whether two builds of one commit give the same program.

## Repairs

Added by the author of the scripts on 2026-12-30, and not reviewed again.

- **1, 2 and 4** are repaired. `tools/sign-release.sh` signs all four files or none, reads each finished file again, and removes older ones first. `tools/fetch-release.sh` leaves nothing behind when a download is not complete. `tools/review-release.sh` now ends with 0, and the workflow `release` runs it.
- **3** is repaired: the steps in the skill have a new order and the missing parts.
- **6** in part: `install.sh` now says which version it installs. The rest is for the owner to decide.
- **5 and 7** stay as they are.

## Second look

2026-12-30 · the same reviewer, commit `fe6c153` compared with `d80f420`

**Nothing serious was found.** Findings 1 to 4 are repaired, except for one rare case of "all four files or none". The repairs bring one small new fault. Neither lets a wrong program be signed or installed, and neither shows the key.

| Question | Verdict |
|---|---|
| 1. Are findings 1 to 4 repaired? | **Yes, with one exception (finding 8).** A full disk, a damaged last file, a missing file, an unknown file and a failure of `openssl` each left no `.release` and no `.part` file. `sh -x` and an exported `key` no longer show the key (seen) |
| 2. Did the repairs bring new faults? | **One small one (finding 9).** The rest holds, see below |
| 3. Are the steps in the skill complete and in the right order? | **Yes** (read) |

**8. One of the four files can stay when the output cannot be written (low, seen).** `tools/sign-release.sh` prints a line after each rename. When that fails, such as with `> FILE` on a full disk, the script stops with an error after the first file, and one good `.release` file stays. A rename that fails halfway would do the same (read). Repair: rename all four first, and print afterwards.

**9. A wrong folder loses its `.release` files (low, seen).** The script removes `*.release` before it checks anything. A folder with the signed files of an earlier version and nothing to sign is emptied. The same happens when the password manager gives no key. Files that were published can be downloaded again. Repair: remove them only after the files and the key are checked.

What else was tried:

- **Folder names** with a space, a quote, a line break or `*` work, and a neighbouring folder that fits the `*` is not touched. An empty name, a folder that does not exist and a name that starts with `-` are refused (seen).
- **`--part`** signs what is there. Any other second word asks for all four files (seen).
- **The trap in `tools/fetch-release.sh`** removes a download that failed, and never a folder that was there before (seen, with pretend programs). After an interruption in `dash`, half a folder can stay. Signing refuses it when a file is missing or cut off. An interrupted signing in `dash` leaves only a `.part` file (seen).
- **The new line in `install.sh`** shows the version from the signed text, after the signature and the checksum are checked. `tools/install-test.py` does not need the output to be JSON (read).
- **The new step in the workflow `release`** needs no rights and leaves nothing for the build. The workflow passed for this commit on x86-64 and arm64 (seen).

`tools/review-release.sh` has a case for findings 8 and 9, and ends with 1 until they are repaired. The workflow `release` runs it, so that fails too until then. With a repaired copy of the script it ended with 0. It ran on macOS and in a container with Debian 13.

Not checked: a real run with the real `gh`, `install.sh` as a whole, and `tools/make-test-releases.sh`, which now uses `--part`. The workflow `install` runs the last two, and was still waiting for this commit. The other points under "Not checked" above still hold.

**Repaired** by the author of the scripts on 2026-12-30: 8 and 9. `tools/sign-release.sh` renames all four files before it prints, and removes older ones only after the files and the key are checked. `tools/review-release.sh` ends with 0 again.
