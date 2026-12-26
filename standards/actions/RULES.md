# GitHub Actions standards 0.1.2

Rules for GitHub Actions workflows, actions and the Dependabot config. zizmor audits them,
offline, in its own pinned image, with every action required to be pinned to a full commit
SHA (`zizmor.yml`).

## What the tool enforces

| Topic | Rule | Enforced by |
| --- | --- | --- |
| Security | Every zizmor audit that runs offline (template injection, excessive permissions, persisted credentials, dangerous triggers, Dependabot cooldown, ...) | zizmor |
| Pinning | Every `uses:` pinned to a full commit SHA, GitHub's own actions included | zizmor (`hash-pin`) |
| Online audits | Audits that need the GitHub API (for example known-vulnerable actions) do not run; check new actions by hand | review |
| Fixes | `zizmor --fix=safe` is the safe auto-fix commit; `--fix=all` counts as hand fixes | review |

## Review rules

- A SHA pin carries the version it stands for in a comment (`# v7.0.1`), and the SHA is
  looked up from the action's repository, never written from memory.
- Workflows get a read-only `GITHUB_TOKEN` (`permissions: contents: read` or less) at the top,
  and widen it only on the job that needs more.
- `actions/checkout` runs with `persist-credentials: false` unless a later step pushes.
