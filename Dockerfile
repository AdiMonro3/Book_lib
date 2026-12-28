# Shelf in one container: the website (built with Node) and the API (Python), which
# serves the website too. Build it from this folder, the top of the repo:
#   docker build -t shelf .

# ---- Stage 1: build the website ----
FROM node:22-slim AS website
WORKDIR /website
# The package lists first, then npm ci: Docker reuses this slow step until they change.
COPY frontend/book_lib/package.json frontend/book_lib/package-lock.json ./
RUN npm ci
COPY frontend/book_lib/ ./
RUN npm run build

# ---- Stage 2: the API, with the built website ----
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /bin/uv

# Compile the .py files now, not on every start, and use this image's Python 3.13.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app

# The packages first, for the same reason as npm ci. --no-dev: no pytest or ruff.
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend/ ./
RUN uv sync --locked --no-dev

ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1

# The meaning model, downloaded now (the same MODEL as in ai/embeddings.py), so a new
# server never waits for it and never needs to reach Hugging Face.
# chmod: let the ordinary user below read every file of it.
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(\"BAAI/bge-small-en-v1.5\", cache_dir=\"/app/models\")" \
    && chmod -R a+rX /app/models

# The website from stage 1. Nothing else from that stage (Node, node_modules) comes along.
COPY --from=website /website/dist /app/site

ENV SITE_DIR=/app/site AI_MODELS_DIR=/app/models HF_HUB_OFFLINE=1

# Run as an ordinary user, not root, so the app can't change the files it runs from.
# It gets a home folder, where libraries may keep small notes of their own.
RUN useradd --create-home shelf
USER shelf

# Cloud Run says which port to use in $PORT (8080 unless set otherwise).
EXPOSE 8080
CMD ["sh", "start.sh"]
