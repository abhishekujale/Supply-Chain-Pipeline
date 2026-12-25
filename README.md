# Secure Container Supply Chain Pipeline

A DevSecOps learning project that builds a hardened container image, validates its base image, scans it, and blocks publishing when CRITICAL vulnerabilities are found.

## Architecture

```mermaid
flowchart TD
    A[Push or pull request] --> B[Base image validation]
    B --> C[Multi-stage Docker build]
    C --> D[Trivy CRITICAL gate]
    D -->|fail| X[Pipeline stops]
    D -->|pass| E[Trivy report and SBOM]
    E --> F[Snyk scan, push events only]
```

Publishing is a separate, manual step:

```mermaid
flowchart LR
    A[Local image] --> B[Trivy gate] -->|pass| C[GitHub Container Registry]
```

## Technology

| Tool | Purpose |
|---|---|
| Ubuntu 26.04 LTS | Development machine (VMware) |
| Docker and Compose | Build and local run |
| Python, Flask, Gunicorn | Sample application |
| Bash | Automation |
| Trivy 0.77.0 | Vulnerability and secret scanning, SBOM |
| Snyk | Dependency and container scanning |
| GitHub Actions | CI |
| GitHub Container Registry | Image storage |

## Project structure

```text
.
├── application/            app.py, requirements.txt
├── docker/                 Dockerfile, docker-compose.yml
├── security/
│   ├── base-image-check.sh
│   ├── vulnerability-gate.sh
│   ├── trivy-scan.sh
│   ├── snyk-scan.sh
│   └── publish.sh
├── scripts/                storage-audit.sh, docker-cleanup.sh
├── .github/workflows/      security-pipeline.yml
├── .dockerignore
├── .gitignore
└── README.md
```

## Prerequisites

- Docker Engine with the Compose plugin
- Git
- `python3-venv` and the Snyk CLI (for the Snyk scan)
- A Snyk account and a GitHub account

## Quick start

Run all commands from the project root.

```bash
docker compose -f docker/docker-compose.yml up -d --build --wait
curl http://127.0.0.1:8000
docker compose -f docker/docker-compose.yml down
```

Expected response: `{"status":"ok"}`

## Security controls

### Image build
- **Multi-stage build:** only the virtual environment and application code are copied from the build stage.
- **Slim base image pinned by digest:** builds use the same base content until the digest is deliberately updated.
- **Non-root user:** the app runs as UID 10001.
- **`.dockerignore`:** keeps `.git`, `.env`, reports and caches out of the build context.

### Runtime (Compose)
| Setting | Effect |
|---|---|
| `read_only` with `tmpfs: /tmp` | Root filesystem cannot be modified |
| `cap_drop: ALL` | Removes Linux capabilities |
| `no-new-privileges` | Blocks privilege escalation through setuid binaries |
| `mem_limit`, `cpus` | Limits resource use |
| `127.0.0.1` port binding | App is reachable only from the local machine |
| Health check | Reports whether the app responds |

## Scripts

| Script | What it does |
|---|---|
| `security/base-image-check.sh` | Fails unless each `FROM` is the approved, digest-pinned image |
| `security/vulnerability-gate.sh IMAGE` | Exits 1 on CRITICAL vulnerabilities or a failed scan |
| `security/trivy-scan.sh IMAGE` | Writes `reports/trivy-report.txt` and `reports/sbom.json` |
| `security/snyk-scan.sh` | Tests dependencies (high and above) and `secure-app:1.0` (critical) |
| `security/publish.sh TAG` | Runs the gate, then pushes to GHCR |
| `scripts/storage-audit.sh` | Shows disk and Docker usage |
| `scripts/docker-cleanup.sh` | Prunes old containers, dangling images and old build cache |

## CI pipeline

`.github/workflows/security-pipeline.yml` runs on pushes and pull requests with read-only repository permission. The checkout action is pinned to a full commit SHA.

The Snyk steps run only on pushes and need a repository secret named `SNYK_TOKEN`.

## Publishing

`publish.sh` needs a GitHub classic token with `write:packages`.

```bash
export GH_USER=your-lowercase-username
docker login ghcr.io -u "$GH_USER"
./security/publish.sh 1.0
docker logout ghcr.io
```

## Vulnerability policy

- CRITICAL findings from Trivy block the pipeline, including those with no fix yet.
- To remediate, update the dependency or base image digest, rebuild and rescan.
- Any exception should be documented, approved and time-limited.

## Supply chain note

In March 2026, malicious Trivy releases and GitHub Action tags were published (CVE-2026-33634). This project uses a later Trivy release and does not use the Trivy GitHub Action. Security tools need the same scrutiny as other dependencies.

## Troubleshooting

| Problem | Fix |
|---|---|
| `permission denied ... docker.sock` | Add your user to the `docker` group, then reboot |
| `snyk auth`: no DISPLAY | Set `SNYK_TOKEN` in the terminal instead |
| Gate reports `GATE ERROR` | Read the Trivy output; check network and disk space |
| Workflow push rejected | Give the token permission to update workflows |

## Known limitations

- The base image check is a simple format check, not a full Dockerfile parser.
- Trivy runs by version tag, not by digest.
- The Snyk CLI is downloaded from the `stable` channel and is not version-pinned.
- Only direct Python dependencies are version-pinned, without hashes.
- The Snyk dependency test uses the host's Python, which may differ from the image's.
- CI does not keep reports as artifacts or publish images.
- Images are not signed and have no build provenance.
- There is no deployment to a remote environment.
- JFrog Artifactory and Xray are not integrated.

## Future improvements

- Pin scanner images and dependency hashes
- Upload reports and the SBOM from CI
- Sign images and generate provenance
- Publish from CI after all scans pass
- Add Artifactory and Xray when an account is available
