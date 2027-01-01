#!/usr/bin/env bash
set -euo pipefail
mkdir -p reports
for s in catalog orders notifications; do
  echo "Scanning $s"
  docker run --rm -v /var/run/docker.sock:/var/run/docker.sock anchore/syft:v1.57.2 "patchpilot-$s:latest" -o spdx-json > "reports/$s.sbom.json"
  docker run --rm -v "$PWD/reports:/work" anchore/grype:v0.122.1 "sbom:/work/$s.sbom.json" -o json > "reports/$s.vulns.json"
done
