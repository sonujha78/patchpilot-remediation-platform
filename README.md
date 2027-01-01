# PatchPilot

Agent-assisted vulnerability remediation: scan, prioritise, patch, test, release and roll back.

![PatchPilot overview](docs/architecture.png)

## Why this project
Scanners report far more findings than a team can fix at once. The hard part is deciding what matters, fixing it without breaking the service and proving it is fixed. PatchPilot practises that whole loop. It is a personal learning project running on one Ubuntu machine.

## Measured results

| Measure | Result |
| --- | --- |
| Findings in the first scan of three services | 2,447 |
| Urgent (P1) findings | 9, covering 2 unique CVEs |
| P1 after the agent's pull request was merged and rescanned | 0 |
| Base image comparison (`3.12.4` vs current `3.12` slim-bookworm) | 817 vs 454 findings |
| Broken release (orders returning 503) | Rolled back automatically |

Counts depend on the vulnerability database on the day of the scan.

## Architecture

```mermaid
flowchart LR
  S[Demo services] --> B[Syft SBOM] --> G[Grype] --> R[Risk engine] --> D[(PostgreSQL)]
  D --> A[LangGraph agent] --> PR[Pull request] --> H{Human review}
  H -->|merge| CI[GitHub Actions: test, scan, sign] --> REG[(GHCR)]
  REG --> V[cosign verify] --> BG[Blue-green release] --> N[Nginx router]
  D --> E[Exporter] --> P[Prometheus] --> AM[Alertmanager]
  P --> GR[Grafana]
  L[Alloy] --> LO[Loki] --> GR
```

## How a fix happens

```mermaid
sequenceDiagram
  participant DB as Findings DB
  participant Ag as Agent
  participant GH as GitHub
  participant Me as Reviewer
  Ag->>DB: Read P1 findings
  Ag->>Ag: Upgrade packages, run tests, rescan
  Ag->>GH: Open pull request
  GH->>GH: CI tests and security scans
  Me->>GH: Review and merge
  GH->>GH: Build, sign and push images
  Me->>Ag: Run release script and approve
```

## Components
- **Services:** `catalog`, `orders`, `notifications` (FastAPI), started with old dependencies on purpose.
- **CI:** tests, Gitleaks, Semgrep, Syft SBOM, Grype report, GHCR push, keyless Cosign signing. Actions are pinned by commit SHA.
- **Risk score:** severity points + EPSS x 30 + 30 if listed in CISA KEV. P1 is KEV or 60 and above; P2 is 30 and above.
- **Agent:** triage, patch, test, verify, pull request. Versions and edits come from fixed code. The local model (`qwen2.5:3b` on Ollama) only writes the PR summary and explains failures. It cannot merge or deploy.
- **Release:** signature check, manual approval, blue-green switch, smoke test, rollback.
- **Infrastructure:** Terraform manages Ollama; Ansible installs Cosign and creates the database password.
- **Observability:** Prometheus, Alertmanager, Grafana, Loki, Alloy.

## Run it
Needs Ubuntu, Docker with Compose, Python 3, Terraform, Ansible and GitHub CLI. The release script verifies images signed by this repository; a fork must change the repository and image names.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt -r platform/requirements.txt -r agents/requirements.txt
ansible-playbook infra/ansible/site.yml
terraform -chdir=infra/terraform init && terraform -chdir=infra/terraform apply
docker exec ollama ollama pull qwen2.5:3b
docker compose -f deploy/compose.yaml up -d --build --wait
bash platform/scan.sh
set -a; source deploy/.env; set +a
export DATABASE_URL="postgresql://postgres:$POSTGRES_PASSWORD@127.0.0.1:55432/patchpilot"
python platform/ingest.py
python agents/graph.py          # opens a pull request if P1 findings exist
export PATH="$HOME/.local/bin:$PATH"
bash deploy/release.sh          # needs: docker login ghcr.io
echo "GRAFANA_PASSWORD=$(openssl rand -hex 12)" >> deploy/.env
docker compose --env-file deploy/.env -f observability/compose.yaml up -d --build
```

Grafana: `http://127.0.0.1:13000`

![Grafana dashboard](docs/dashboard.png)

## Failure scenarios
Ten scripts with [runbooks](runbooks/README.md): `bash scenarios/run.sh <1-10>`. They cover a critical CVE, a broken upgrade, a failing release, an old base image, no available fix, a leaked key, an unsigned image, stale scans, a full disk and an unpinned CI action.

## Problems met while building
- Semgrep blocked CI with an SSRF warning. The data flow showed a false positive, suppressed on that line with a reason.
- "Password authentication failed" was really a port already in use by another database.
- The first alert test missed `ServiceDown` because rules were evaluated only once a minute.
- The disk alert fired for real on the build machine.

## Limitations and next steps
- Single machine, demo data, manual release from the terminal.
- The agent handles only P1 findings in Python and Debian packages.
- The base image upgrade has been measured but not yet applied.
- Risk exceptions are listed when expired but do not yet change priority.
- Not built yet: distributed tracing, load tests, backup drills, encrypted secrets management.

## License
MIT
