FROM docker.io/library/rust:1.99.0-slim-trixie AS rust
FROM ghcr.io/astral-sh/uv:0.13.12-python3.15-trixie-slim AS builder

COPY --from=rust /usr/local/cargo /usr/local/cargo
COPY --from=rust /usr/local/rustup /usr/local/rustup
ENV CARGO_HOME=/usr/local/cargo \
    RUSTUP_HOME=/usr/local/rustup \
    PATH="/usr/local/cargo/bin:$PATH"

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ca-certificates curl git g++ pkg-config libicu-dev ffmpeg \
        libavformat-dev libavcodec-dev libavdevice-dev \
        libavutil-dev libavfilter-dev libswscale-dev libswresample-dev && \
    rm -rf /var/lib/apt/lists/*

# Enable bytecode compilation for faster startup
ENV UV_COMPILE_BYTECODE=1
# Omit development dependencies
ENV UV_NO_DEV=1
# Ensure installed tools are accessible
ENV UV_TOOL_BIN_DIR=/usr/local/bin

WORKDIR /app

# Copy dependency files first for optimal layer caching
COPY pyproject.toml uv.lock ./
COPY libs libs

# Install dependencies first (without the project itself)
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --compile-bytecode

COPY sophie_bot/utils/ai_tokenizer_assets.py sophie_bot/utils/ai_tokenizer_assets.py
RUN uv run --no-sync python sophie_bot/utils/ai_tokenizer_assets.py

COPY sophie_bot/utils/spam_classifier.py sophie_bot/utils/spam_classifier.py
RUN uv run --no-sync python sophie_bot/utils/spam_classifier.py

# Copy the project source code
COPY sophie_bot sophie_bot
COPY locales locales
COPY tools tools
# Read at runtime by the AI help tool
COPY wiki_docs wiki_docs
COPY Makefile Makefile

# Install the project itself
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --compile-bytecode

# Compile translations
RUN uv run --no-sync pybabel compile -d locales -D sophie --statistics

# Inject version information
ARG BRANCH_NAME=Local
ARG COMMIT_HASH=unknown
RUN SOPHIE_VERSION=$(python -c "import tomllib; print(tomllib.load(open('pyproject.toml', 'rb'))['project']['version'])") && \
    echo "SOPHIE_VERSION = \"$SOPHIE_VERSION\"" > /app/sophie_bot/versions.py && \
    echo "SOPHIE_COMMIT = \"$COMMIT_HASH\"" >> /app/sophie_bot/versions.py && \
    echo "SOPHIE_BRANCH = \"$BRANCH_NAME\"" >> /app/sophie_bot/versions.py

# Runtime stage - minimal image without uv
FROM docker.io/library/python:3.15.2-slim-trixie

RUN groupadd --system --gid 999 sophie && \
    useradd --system --gid 999 --uid 999 --create-home sophie && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        libicu-dev libavformat61 libavcodec61 libavdevice61 \
        libavutil59 libswscale8 libswresample5 libavfilter10 && \
    rm -rf /var/lib/apt/lists/*

# Python runtime settings
ENV PYTHONFAULTHANDLER=1 \
    PYTHONHASHSEED=random \
    PYTHONUNBUFFERED=1

# Copy the virtualenv from builder (contains all dependencies)
COPY --from=builder --chown=sophie:sophie /app/.venv /app/.venv

# Copy application source code and assets (editable install references these)
COPY --from=builder --chown=sophie:sophie /app/sophie_bot /app/sophie_bot
COPY --from=builder --chown=sophie:sophie /app/locales /app/locales
COPY --from=builder --chown=sophie:sophie /app/tools /app/tools
COPY --from=builder --chown=sophie:sophie /app/wiki_docs /app/wiki_docs

# Place virtualenv at the front of PATH
ENV PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Switch to non-root user
USER sophie

# Liveness probe: dispatches on MODE (HTTP for rest, redis heartbeat for bot/scheduler)
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD ["python", "-m", "sophie_bot.healthcheck"]

# Run the application directly (no uv needed at runtime)
CMD ["python", "-m", "sophie_bot"]
