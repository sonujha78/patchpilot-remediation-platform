#!/usr/bin/env bash
# Usage (repo root): bash scenarios/run.sh <1-10>
set -uo pipefail
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
grype=anchore/grype:v0.122.1
psql() { docker compose -f deploy/compose.yaml exec -T db psql -U postgres -d patchpilot "$@"; }
expect_fail() { if "$@"; then echo "NOT reproduced"; exit 1; else echo "REPRODUCED: blocked or failed as expected"; fi; }

case "${1:-}" in
1) echo "starlette==0.38.6" > "$tmp/requirements.txt"
   docker run --rm -v "$tmp:/w:ro" $grype dir:/w ;;
2) cp services/catalog/{app.py,test_app.py,requirements.txt} requirements-dev.txt "$tmp/"
   sed -i '/python-multipart/d' "$tmp/requirements.txt"
   expect_fail docker run --rm -v "$tmp:/w" -w /w python:3.12-slim-bookworm sh -c \
     "pip install -q -r requirements.txt -r requirements-dev.txt && PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider" ;;
3) BROKEN_CATALOG_URL=http://nowhere:8000 bash deploy/release.sh ;;
4) for img in python:3.12.4-slim-bookworm python:3.12-slim-bookworm; do
     docker pull -q $img >/dev/null
     n=$(docker run --rm -v /var/run/docker.sock:/var/run/docker.sock $grype $img -q | tail -n +2 | wc -l)
     echo "$img: $n findings"
   done ;;
5) psql -c "SELECT priority, count(*) AS no_fix_yet FROM findings WHERE fixed_in='' GROUP BY 1 ORDER BY 1"
   echo "Expired risk exceptions:"
   awk -F, -v today="$(date +%F)" 'NR>1 && $3<today' platform/exceptions.csv ;;
6) openssl genrsa -out "$tmp/leaked.pem" 2048 2>/dev/null
   expect_fail docker run --rm -v "$tmp:/w:ro" ghcr.io/gitleaks/gitleaks:v8.30.1 dir /w --redact ;;
7) expect_fail cosign verify nginx:1.27-alpine \
     --certificate-identity https://github.com/sonujha78/patchpilot-remediation-platform/.github/workflows/ci.yml@refs/heads/main \
     --certificate-oidc-issuer https://token.actions.githubusercontent.com ;;
8) touch -d "2 days ago" reports/*.vulns.json
   echo "Wait 1 minute, then check http://127.0.0.1:19093 for ScanStale. Recover: bash platform/scan.sh" ;;
9) df -h /; docker system df
   curl -s http://127.0.0.1:19093/api/v2/alerts | grep -o '"alertname":"DiskAlmostFull"' || echo "No disk alert now" ;;
10) sed 's/@[0-9a-f]\{40\}.*/@v7/' .github/workflows/ci.yml > "$tmp/ci.yml"
    check() { ! grep -E 'uses:' "$1" | grep -vE '@[0-9a-f]{40}'; }
    check .github/workflows/ci.yml && echo "Real workflow: all actions pinned"
    expect_fail check "$tmp/ci.yml" ;;
*) echo "Usage: bash scenarios/run.sh <1-10>"; exit 1 ;;
esac
