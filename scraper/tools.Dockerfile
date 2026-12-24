# Tools image: Python and uv, for format, lint, type checks and tests.
FROM ghcr.io/astral-sh/uv:0.14.0-python3.15-alpine@sha256:a35be57a1de9f9da8e1bfa297c227b3a9b936d94325b1d865a95390b5c3c4dd1

# The environment is outside /app because compose mounts the project over /app.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_CACHE=1 \
    PATH="/opt/venv/bin:$PATH"
# Poppler reads PDF menus, Tesseract the ones that are pictures: "srp" is Serbian in Cyrillic, and
# Croatian stands in for Serbian in Latin. Alpine drops old builds: raise a version when this fails.
RUN apk add --no-cache \
        poppler-utils=25.12.0-r0 \
        tesseract-ocr=5.5.1-r0 \
        tesseract-ocr-data-hrv=5.5.1-r0 \
        tesseract-ocr-data-srp=5.5.1-r0
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project

# The project is not baked in: compose mounts it at /app. The uv entrypoint is reset.
ENTRYPOINT []
