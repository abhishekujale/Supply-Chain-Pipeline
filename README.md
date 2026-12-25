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
| Jenkins | On-demand image scanning of a Git repository |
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
├── autoscan/               app.py (web app)
├── jenkins/                Dockerfile, docker-compose.yml, Jenkinsfile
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

## Jenkins on-demand image scan

Enter a public Git URL, and Jenkins builds and scans every `Dockerfile`, `Dockerfile.*` or `*.Dockerfile` in the repository.

> **Warning:** building a repository runs its code, and Jenkins has access to the Docker socket, which gives root-level control of the host. Scan trusted repositories only.

### Start Jenkins

```bash
export DOCKER_GID=$(stat -c %g /var/run/docker.sock)
docker compose -f jenkins/docker-compose.yml up -d --build
docker compose -f jenkins/docker-compose.yml exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
```

Open `http://127.0.0.1:8080`, install the suggested plugins, create a **Pipeline** job named `image-scan` and paste in `jenkins/Jenkinsfile`. Run **Build Now** once to register the parameters.

### Parameters

| Parameter | Meaning |
|---|---|
| `GIT_URL` | Public HTTPS repository URL |
| `BRANCH` | Branch to scan (default `main`) |
| `CONTEXT` | `repo-root` or `dockerfile-folder` |

### Results

- Each image is scanned for HIGH and CRITICAL vulnerabilities and secrets.
- The build fails on a CRITICAL vulnerability, a build error, a scan error or when no Dockerfile is found.
- Secrets and HIGH vulnerabilities are reported but do not fail the build.
- The remaining images are still processed after one fails.
- Reports are saved as build artifacts.

## Repository scan web app

Paste a public GitHub URL and click **Scan**. The app clones the repository, builds each Dockerfile, scans each image with Trivy and shows the findings.

> **Warning:** building runs the repository's code on the host. Scan trusted repositories only.

### Run

Needs Docker, Git and `python3-venv`. From the project root:

```bash
cd autoscan
python3 -m venv .venv
.venv/bin/pip install flask==3.1.3
(umask 077; read -rsp "Password: " PW; printf '%s' "$PW" > password)
.venv/bin/python app.py
```

The password step applies to the network version of `app.py`. Enter any username and that password.

The app listens on port 5000. The network version listens on `0.0.0.0`, so open `http://VM_IP:5000`.

### Results

| Result | Meaning |
|---|---|
| `PASS` | No CRITICAL vulnerabilities |
| `BLOCKED` | At least one CRITICAL vulnerability |
| `BUILD FAILED` | The image could not be built |
| `SCAN ERROR` | The image could not be saved or scanned |

HIGH vulnerabilities and detected secrets are listed but do not block.

### Network security

The password travels over plain HTTP. Use a trusted network only and never expose the port to the internet. Do not commit `password` or `.venv`.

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
- The web app has no HTTPS, build isolation or saved scan history.
- The web app supports public GitHub repositories only.
- Jenkins uses the host's Docker daemon and is not isolated for untrusted code.
- The Jenkins scan supports public repositories only and does not run Snyk or the base image check.
- The Jenkins base image uses a moving tag, and its plugins are not pinned.

## Future improvements

- Pin scanner images and dependency hashes
- Upload reports and the SBOM from CI
- Sign images and generate provenance
- Publish from CI after all scans pass
- Add Artifactory and Xray when an account is available
