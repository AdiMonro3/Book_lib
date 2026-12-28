#!/bin/sh
# How the container starts Shelf (the Dockerfile's CMD).
set -e

# First bring the tables up to date. With nothing to do, it takes about a second.
alembic upgrade head

# Then the API, which serves the website too, on the port Cloud Run gives in $PORT.
# --proxy-headers: believe Cloud Run's proxy when it says the visit came over https.
exec uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8080}" \
    --proxy-headers --forwarded-allow-ips "*"
