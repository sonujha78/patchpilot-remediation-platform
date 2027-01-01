# Runbooks

## 1. Critical library vulnerability

- Reproduce: `bash scenarios/run.sh 1`
- Detect: Grype reports a high-risk package
- Fix: Run ingest, then the agent; review and merge its PR
- Prevent: Scheduled scans and risk ranking

## 2. Upgrade breaks tests

- Reproduce: `bash scenarios/run.sh 2`
- Detect: CI test job fails
- Fix: Read the log, restore or pin the dependency
- Prevent: Tests must pass before merge

## 3. Healthy containers, failing release

- Reproduce: `bash scenarios/run.sh 3`
- Detect: Smoke test returns 503
- Fix: Automatic rollback; check CATALOG_URL
- Prevent: Smoke test through the router

## 4. Outdated base image

- Reproduce: `bash scenarios/run.sh 4`
- Detect: Old tag has more findings than the current one
- Fix: Upgrade the base image, rebuild, rescan
- Prevent: Regular base image updates

## 5. No fixed version yet

- Reproduce: `bash scenarios/run.sh 5`
- Detect: Finding has an empty fixed_in
- Fix: Add an exception with owner and expiry to platform/exceptions.csv
- Prevent: Review expired exceptions

## 6. Secret committed

- Reproduce: `bash scenarios/run.sh 6`
- Detect: Gitleaks fails
- Fix: Revoke and rotate first, then remove from history
- Prevent: Secret scan on every push

## 7. Unsigned image

- Reproduce: `bash scenarios/run.sh 7`
- Detect: cosign verify fails
- Fix: Do not deploy; rebuild through CI
- Prevent: Verify signature before deploy

## 8. Stale scan data

- Reproduce: `bash scenarios/run.sh 8`
- Detect: ScanStale alert
- Fix: Run platform/scan.sh and ingest
- Prevent: Alert on scan age

## 9. Disk almost full

- Reproduce: `bash scenarios/run.sh 9`
- Detect: DiskAlmostFull alert
- Fix: Prune build cache and dangling images
- Prevent: Disk alert and regular cleanup

## 10. Compromised CI action

- Reproduce: `bash scenarios/run.sh 10`
- Detect: Action referenced by a movable tag
- Fix: Pin to a verified commit SHA, rotate credentials
- Prevent: SHA pinning
