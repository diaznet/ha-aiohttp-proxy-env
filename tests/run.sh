#!/bin/sh
# Test the integration in a Home Assistant container, without and with it.
#
#   tests/run.sh [image]
#
# image defaults to ghcr.io/home-assistant/home-assistant:stable.
# DOCKER=podman to use Podman; DOCKER_NETWORK=host where the default
# network does not work (rootful Podman machines).
set -eu
image=${1:-ghcr.io/home-assistant/home-assistant:stable}
docker=${DOCKER:-docker}
repo=$(cd "$(dirname "$0")/.." && pwd)

status=0
for scenario in baseline patched; do
    echo "=== $scenario: $image"
    $docker run --rm ${DOCKER_NETWORK:+--network "$DOCKER_NETWORK"} \
        -v "$repo:/repo:ro" --entrypoint sh "$image" \
        /repo/tests/in_container.sh "$scenario" || status=1
done
exit $status
