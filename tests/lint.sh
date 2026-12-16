#!/bin/sh
# ruff and mypy, in the Home Assistant image so that mypy sees Home Assistant:
#
#   tests/lint.sh [image]
#
# image defaults to ghcr.io/home-assistant/home-assistant:stable; DOCKER and
# DOCKER_NETWORK as for run.sh.  Needs the network to install the linters.
set -eu
image=${1:-ghcr.io/home-assistant/home-assistant:stable}
docker=${DOCKER:-docker}
repo=$(cd "$(dirname "$0")/.." && pwd)

$docker run --rm ${DOCKER_NETWORK:+--network "$DOCKER_NETWORK"} \
    -v "$repo:/repo:ro" -w /repo --entrypoint sh "$image" -c '
        set -e
        uv pip install --quiet --system ruff mypy
        echo "--- ruff check"; ruff check --no-cache .
        echo "--- ruff format"; ruff format --no-cache --check --diff .
        # Home Assistant is installed in a way mypy does not follow.
        echo "--- mypy"; MYPYPATH=/usr/src/homeassistant mypy --cache-dir /tmp/mypy
    '
