# renovatebot-security-cicd

A demo of self-hosted **Renovate** (on a private GitHub Actions runner) working
with **Dependabot**:

| Who | Does what |
| --- | --------- |
| Dependabot **alerts** | Find CVEs in the dependency graph |
| Renovate | Reads those alerts (plus OSV) and opens the **security PRs**. Also opens routine update PRs |
| Dependabot updates | Turned off (`open-pull-requests-limit: 0`), so it never opens duplicate PRs |

## Layout

```text
src/inventory_app/      tiny inventory CLI (config loader, model, HTML report)
tests/                  pytest suite
config/inventory.yaml   sample data
requirements.txt        pinned runtime deps (INTENTIONALLY VULNERABLE)
requirements-dev.txt    dev deps
renovate.json           repo-level Renovate config
.github/workflows/renovate.yml   self-hosted Renovate run
.github/dependabot.yml           Dependabot set to alerts only
```

```bash
pip install -r requirements-dev.txt
pytest
PYTHONPATH=src python -m inventory_app.cli config/inventory.yaml
```

## Intentional vulnerabilities

| Package | Version | CVE | Where it is used |
| ------- | ------- | --- | ---------------- |
| PyYAML | 5.3.1 | CVE-2020-14343 (RCE) | `config.py` calls `yaml.load(..., FullLoader)` |
| requests | 2.25.1 | CVE-2023-32681, CVE-2024-35195 | `report.fetch_prices` |
| Jinja2 | 2.11.2 | CVE-2024-22195, CVE-2024-34064 (`xmlattr` XSS) | `report.render_report` |
| urllib3 | 1.26.16 | CVE-2023-43804, CVE-2023-45803, CVE-2024-37891 (header leak on redirect) | `healthcheck.check_supplier` |
| Werkzeug | 2.1.2 | CVE-2023-25577, CVE-2023-46136, CVE-2024-49767 (multipart DoS), CVE-2023-23934 | `upload.parse_inventory_upload` |

> Upgrading PyYAML alone fixes the CVE. Switching `config.py` to `yaml.safe_load` is still the correct code fix.

## Setup

### 1. Repository settings (Settings → Advanced Security)

- **Dependency graph**: on
- **Dependabot alerts**: on
- **Dependabot security updates**: **off** (Renovate opens these PRs instead)

### 2. GitHub App credentials

Renovate authenticates as the GitHub App **renovate-sec-nic**. Each run, the
workflow uses `actions/create-github-app-token` to create a 1-hour installation
token from the app's credentials and passes it to Renovate as `RENOVATE_TOKEN`.
Commits are made through the API (`platformCommit`), so they appear as
*Verified* and are authored by `renovate-sec-nic[bot]`.

| Name | Kind | Value |
| ---- | ---- | ----- |
| `RENOVATE_APP_CLIENT_ID` | Actions **variable** | App settings → *General* → **Client ID** (`Iv23...`) |
| `RENOVATE_APP_PRIVATE_KEY` | Actions **secret** | App settings → *Credentials* → **Key pairs** → generate a new key pair (the whole `.pem`). *Client secrets* are for OAuth and aren't needed |

```bash
gh variable set RENOVATE_APP_CLIENT_ID --body "Iv23xxxxxxxxxxxx"
gh secret set RENOVATE_APP_PRIVATE_KEY < ~/Downloads/renovate-sec-nic.*.private-key.pem
```

The app must be **installed on this repository** (Settings → Applications →
renovate-sec-nic → Configure → Repository access). It needs these
**repository permissions**:

| Permission | Access |
| ---------- | ------ |
| Contents | Read & write |
| Pull requests | Read & write |
| Issues | Read & write (Dependency Dashboard) |
| Workflows | Read & write (so Renovate can update `.github/workflows/*`) |
| Dependabot alerts | **Read** (required for `vulnerabilityAlerts`) |
| Commit statuses, Checks | Read & write |
| Metadata | Read |

If you change the app's permissions, accept the new permissions on the installation
page, otherwise tokens keep the old set.

The default `GITHUB_TOKEN` won't work. It can't read Dependabot alerts, and
PRs opened with it don't trigger other workflows.

### 3. Self-hosted runner on OpenShift (no Docker)

The runner runs on OpenShift, where Docker-in-Docker and the Docker socket aren't
available. Instead of `renovatebot/github-action`, which runs Renovate through
`docker run`, the runner image itself contains Renovate and every toolchain it
needs. The workflow then just calls `renovate` with `binarySource: global`.

| Path | Purpose |
| ---- | ------- |
| [`docker/Dockerfile`](docker/Dockerfile) | Runner image: `ghcr.io/actions/actions-runner` with Renovate, Node.js, Temurin JDK, sbt, Python (uv, poetry, pip-tools) and Terraform |
| [`docker/entrypoint.sh`](docker/entrypoint.sh) | Adds a passwd entry for OpenShift's random UID (needed by git, Java, Python) |
| [`docker/arc-values.yaml`](docker/arc-values.yaml) | Example Helm values for Actions Runner Controller (`gha-runner-scale-set`) |
| [`.github/workflows/renovate-image.yml`](.github/workflows/renovate-image.yml) | Builds the image on a GitHub-hosted runner and pushes `ghcr.io/<owner>/renovate-runner` |

How it fits OpenShift:

- It runs under the default **restricted-v2** SCC: a random non-root UID with
  GID 0, no privileges, and no Docker. `/home/runner` and `/etc/passwd` are
  writable by group 0.
- Jobs run directly in the runner pod (ARC without `containerMode`), so no
  Docker or Kubernetes container hooks are needed.
- The workflow's `runs-on: renovate-openshift` must match the ARC
  `runnerScaleSetName`.
- Renovate keeps the image updated: every tool version is an `ARG` with a
  `# renovate:` comment, matched by the `customManagers:dockerfileVersions`
  preset. The JDK follows the Temurin 21 apt repo, so it gets patched by the
  weekly rebuild.

Deploy:

```bash
# Pull secret for the private GHCR package (PAT with read:packages)
oc create secret docker-registry ghcr-pull -n arc-runners \
  --docker-server=ghcr.io --docker-username=<user> --docker-password=<token>

# ARC controller (once per cluster), then the Renovate scale set
helm install arc oci://ghcr.io/actions/actions-runner-controller-charts/gha-runner-scale-set-controller -n arc-systems --create-namespace
helm install renovate-openshift oci://ghcr.io/actions/actions-runner-controller-charts/gha-runner-scale-set \
  -n arc-runners -f docker/arc-values.yaml --set githubConfigSecret=<arc-github-secret>
```

The runner pod needs outbound access to `github.com`, `api.github.com`,
`objects.githubusercontent.com`, and the registries Renovate queries:
`pypi.org`, `registry.npmjs.org`, `repo.maven.apache.org`,
`registry.terraform.io`, `releases.hashicorp.com`.

### 4. Run it

Go to Actions → **Renovate** → *Run workflow*. Choose `dryRun: full` and
`logLevel: debug` for a first run that changes nothing. After that it runs every 4
hours by cron.

## Renovate behaviour (`renovate.json`)

- Security PRs: opened immediately, at any time, labelled `security`, with no release-age wait.
- Routine updates: opened Monday before 6am, and only for releases older than 3 days. They're grouped by runtime deps, dev deps, and GitHub Actions.
- Jinja2 and MarkupSafe always update together. Jinja2 2.x breaks with MarkupSafe ≥ 2.1.
- GitHub Actions are pinned to commit SHAs, and Renovate keeps the pins updated.
- The Dependency Dashboard issue lists pending updates and OSV vulnerabilities.

## References

- <https://docs.renovatebot.com/configuration-options/>

### Other ecosystems (Terraform, Scala, Node.js, Java)

Renovate finds these files automatically. You only need to add a manifest to the repo.

| Ecosystem | Files | Grouping / policy |
| --------- | ----- | ----------------- |
| Terraform | `*.tf`, `.terraform.lock.hcl`, `.terraform-version`, `terragrunt.hcl`, `.tflint.hcl` | Terraform CLI in its own PR. Non-major provider and module updates grouped. **Major provider/module updates need Dependency Dashboard approval** |
| Scala | `build.sbt`, `project/*.sbt`, `project/build.properties`, `.scalafmt.conf` | Libraries and sbt plugins grouped. Scala compiler, sbt and scalafmt grouped as "scala toolchain". Scala 2 → 3 is never proposed |
| Node.js | `package.json` + npm/yarn/pnpm lock files, `.nvmrc`, `.node-version` | Dependencies and devDependencies in separate groups. `@types/*` grouped. Node only moves to even (LTS) majors. `rangeStrategy: bump` |
| Java | `pom.xml`, `build.gradle(.kts)`, `gradle/libs.versions.toml`, `mvnw`/`gradlew` wrappers | Non-major updates grouped. Spring Boot and test libraries get their own groups. Build tool wrappers in their own PR |
| Shared | `.tool-versions`, `mise.toml` | Runtime versions grouped as "toolchain versions" |

Each ecosystem's PRs also get a label (`terraform`, `scala`, `nodejs`, `java`).
Lock file maintenance (for npm, yarn, pnpm and Terraform lock files) runs
every Monday before 6am.

CVE coverage depends on the ecosystem. Dependabot alerts, and therefore Renovate
security PRs, cover npm, Maven and Gradle. They don't cover sbt, so for Scala
add the `scalacenter/sbt-dependency-submission` action or rely on
`osvVulnerabilityAlerts`. Neither source covers Terraform providers.
