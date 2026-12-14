#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."

container=emora-nao-live
image=emora-nao-local
port=7860

if ! docker info >/dev/null 2>&1; then
  echo 'Docker is unavailable. Use the EMORA Studio · Live NAO Codespaces configuration or start Docker.' >&2
  exit 1
fi

if [[ "$(docker container inspect --format '{{.State.Running}}' "$container" 2>/dev/null || true)" != true ]]; then
  docker build --platform linux/amd64 --build-arg EMORA_BUILD_TARGET=webots-local-model --tag "$image" .
  docker run --detach --rm --name "$container" --publish "127.0.0.1:$port:7860" \
    --env EMORA_WEBOTS_MOTION_PROFILE "$image"
fi

echo 'Waiting for Webots NAO and the Studio camera…'
for _ in {1..45}; do
  if curl --fail --silent --max-time 2 "http://127.0.0.1:$port/api/simulator/ready" >/dev/null; then
    echo "EMORA Studio is ready. In Codespaces, open port $port from the Ports tab."
    exit 0
  fi
  sleep 2
done

echo "Webots did not become ready on port $port. Check the simulator logs below." >&2
docker logs --tail 40 "$container" >&2 || true
exit 1
