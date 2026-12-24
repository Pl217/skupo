# Tools image: Playwright's Node and browsers and pnpm, for format, lint, type checks, tests and build.
# The `base` stage has the tools but no packages: the lock file is made with it.
FROM mcr.microsoft.com/playwright:v1.66.1-resolute@sha256:07fc423d482c7c7f6d901f2f0ed3b1c8d091210f10d413a4ea03d8d3a24ec8d7 AS base
COPY --from=ghcr.io/pnpm/pnpm:12.29.0@sha256:c1e1c5314d3d41c540c138073b33094f482ebbff3e8b6f80e3ad62157664377c /opt/pnpm /opt/pnpm
RUN for bin in pnpm pn; do ln -s "/opt/pnpm/$bin" "/usr/local/bin/$bin"; done
# The store lives inside node_modules, on the same filesystem, so pnpm can hard-link
# from it at build time and again when compose mounts a volume over node_modules.
# No update checks: pnpm's on install, and npm's (the image has npm too) on any run.
ENV pnpm_config_store_dir=/app/web/node_modules/.pnpm-store \
    pnpm_config_update_notifier=false \
    npm_config_update_notifier=false
WORKDIR /app/web

FROM base
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

# The project is not baked in: compose mounts it, and a volume keeps these packages
# on top of it, so nothing is installed on the host.
