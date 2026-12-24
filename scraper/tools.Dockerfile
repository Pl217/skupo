# Tools image: Python and uv, for format, lint, type checks and tests.
FROM ghcr.io/astral-sh/uv:0.14.0-python3.15-alpine@sha256:a35be57a1de9f9da8e1bfa297c227b3a9b936d94325b1d865a95390b5c3c4dd1

# The environment is outside /app because compose mounts the project over /app.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_CACHE=1 \
    PATH="/opt/venv/bin:$PATH"
# Reads the text of PDF menus. Alpine drops old builds: raise the version when this fails.
RUN apk add --no-cache poppler-utils=25.12.0-r0
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project

# The project is not baked in: compose mounts it at /app. The uv entrypoint is reset.
ENTRYPOINT []
