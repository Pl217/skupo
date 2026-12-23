# Shell standards 0.1.0

Rules for shell scripts in any project: the hook, CI helpers, tooling scripts. ShellCheck
checks every script, in its own pinned image, with every default check and the optional
checks listed in `shellcheckrc`.

## What the tool enforces

| Topic | Rule | Enforced by |
| --- | --- | --- |
| Correctness | Every ShellCheck check, plus the optional ones in `shellcheckrc` | ShellCheck |
| Scope | `*.sh`, `*.bash`, `.githooks/*`, and extensionless files with a sh/bash/dash/ksh shebang | `check.sh` |
| Fixes | ShellCheck's suggested fixes (`--format=diff`, applied with `git apply`) are not marked safe: each rule is its own hand-fix commit | review |

## Review rules

- POSIX `sh` unless the script needs bash; then say so in the shebang (`#!/usr/bin/env bash`).
- `set -eu` at the top of every script that runs commands.
- A script prints help on `-h` and `--help` (what it does, usage, exit codes when they
  matter) and exits 0; with missing or wrong arguments it prints the help to stderr and
  exits non-zero. Sourced files and scripts with no arguments and no options need none.
- Every tool a script calls runs in Docker unless it is `git`, `docker` or a read-only
  shell tool.
