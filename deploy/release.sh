#!/usr/bin/env bash
# Usage: bash deploy/release.sh [rollback]
set -euo pipefail
cd "$(dirname "$0")"

REPO=sonujha78/patchpilot-remediation-platform
active=$(cat router/active 2>/dev/null || true)

switch_to() {
  mkdir -p router
  cat > router/default.conf << CONF
server {
    listen 80;
    location /catalog/       { proxy_pass http://catalog-$1:8000/; }
    location /orders/        { proxy_pass http://orders-$1:8000/; }
    location /notifications/ { proxy_pass http://notifications-$1:8000/; }
}
CONF
  docker compose -f router.yaml up -d --wait
  docker compose -f router.yaml exec router nginx -s reload
  echo "$1" > router/active
  sleep 2
}

smoke() {
  curl -fsS -X POST "http://127.0.0.1:18090/orders/orders?product_id=1&qty=2" | grep -q '"total":2400'
}

if [[ "${1:-}" == "rollback" ]]; then
  [[ -n "$active" ]] || { echo "Nothing to roll back"; exit 1; }
  previous=$([[ "$active" == blue ]] && echo green || echo blue)
  [[ -n "$(docker ps -q --filter "label=com.docker.compose.project=pp-$previous")" ]] || { echo "No previous release running"; exit 1; }
  switch_to "$previous"
  smoke && echo "Rolled back to $previous"
  exit
fi

export COLOR=$([[ "$active" == blue ]] && echo green || echo blue)
tag=$(git rev-parse HEAD)
docker network inspect patchpilot_edge >/dev/null 2>&1 || docker network create patchpilot_edge >/dev/null

for s in catalog orders notifications; do
  image="ghcr.io/sonujha78/patchpilot-$s"
  docker pull -q "$image:$tag"
  ref=$(docker inspect --format '{{index .RepoDigests 0}}' "$image:$tag")
  cosign verify "$ref" \
    --certificate-identity "https://github.com/$REPO/.github/workflows/ci.yml@refs/heads/main" \
    --certificate-oidc-issuer https://token.actions.githubusercontent.com >/dev/null
  echo "Signature verified: $s"
  export "${s^^}_IMAGE=$ref"
done

read -rp "Deploy ${tag:0:7} to $COLOR? (yes/no) " answer
[[ "$answer" == yes ]] || { echo "Cancelled"; exit 0; }

docker compose -p "pp-$COLOR" -f release.yaml up -d --wait
switch_to "$COLOR"

if smoke; then
  echo "Release OK: $COLOR is live"
else
  echo "Smoke test FAILED on $COLOR"
  if [[ -n "$active" ]]; then
    switch_to "$active"
    smoke && echo "Rolled back to $active"
  fi
  exit 1
fi
