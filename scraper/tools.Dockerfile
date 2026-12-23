# Tools image: Python and uv, for format, lint, type checks and tests.
FROM ghcr.io/astral-sh/uv:0.13.15-python3.15-alpine@sha256:e86c786ee5b4a5bd8ef9e1434a2b9557f339a18613c14f6a524eaa53357b40dc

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
