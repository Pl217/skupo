# Dockerfile standards 0.1.0

Rules for every Dockerfile in a project, tools images and the project's own images alike.
hadolint checks them, in its own pinned image, with every rule on and every finding failing
(`failure-threshold: style` in `hadolint.yaml`).

## What the tool enforces

| Topic | Rule | Enforced by |
| --- | --- | --- |
| Correctness and good practice | Every hadolint rule (DL codes), and ShellCheck on `RUN` lines | hadolint |
| Scope | `Dockerfile`, `Dockerfile.*`, `*.Dockerfile`, `*.dockerfile` | `check.sh` |
| Exceptions | Only inline, `# hadolint ignore=<rule> -- <why>`, on the instruction it is about | review |
| Base image pins | Every `FROM` pinned by exact tag and digest | `DOCKER-PIN-001` (/standards) |

## Review rules

- The smallest base that runs the tools (alpine, slim or distroless); a bigger one only when
  a tool cannot run on the smaller one, with the reason in a comment.
- Multi-stage builds keep compilers, build tools and caches out of the final image; no dev
  tools, docs or package caches in it.
- A `.dockerignore` next to every build context lets in only what is copied.
- No `user:` / `--user` with rootless Docker; with rootful Docker, dev services run as the
  host user.
