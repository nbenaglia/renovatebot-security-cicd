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

### 3. Self-hosted runner

- Register it on this repo (Settings → Actions → Runners). The workflow uses
  `runs-on: [self-hosted, linux]`; change the labels to match your runner.
- **Docker** must be installed, and the runner user must be able to use it
  (it should be in the `docker` group). The action runs
  `ghcr.io/renovatebot/renovate` in a container.
- The runner needs outbound access to `github.com`, `api.github.com`,
  `ghcr.io`, `pypi.org` and `files.pythonhosted.org`.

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
