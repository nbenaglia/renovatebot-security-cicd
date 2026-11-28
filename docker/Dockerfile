# Self-hosted GitHub Actions runner image for Renovate on OpenShift.
#
# - No Docker needed: Renovate runs as a plain CLI (binarySource=global) and
#   uses the toolchains installed below instead of pulling containers.
# - OpenShift-ready: works under the "restricted-v2" SCC (random UID, GID 0).
#   Writable paths are owned by group 0 with group rwX, and the entrypoint adds
#   a passwd entry for the random UID.
# - Every version is an ARG with a "# renovate:" comment, so Renovate keeps
#   this image up to date (preset customManagers:dockerfileVersions).
#
# Toolchains: Java (Temurin JDK), Scala (sbt), Python (uv, poetry, pip-tools),
# Terraform, Node.js (needed by Renovate; also npm/yarn/pnpm through corepack).

FROM ghcr.io/actions/actions-runner:2.338.2@sha256:6d0b2d80d80f143f77dcb676e50920100bbb547e39e883454d57f45ab8c31300

ARG TARGETARCH

# renovate: datasource=npm depName=renovate
ARG RENOVATE_VERSION=45.3.2
# renovate: datasource=node-version depName=node versioning=node
ARG NODE_VERSION=24.22.3
# Temurin LTS major. Patch releases come from the Adoptium apt repo on each rebuild.
ARG JAVA_MAJOR_VERSION=21
# renovate: datasource=github-releases depName=sbt/sbt extractVersion=^v(?<version>.*)$
ARG SBT_VERSION=1.13.1
# renovate: datasource=github-releases depName=hashicorp/terraform extractVersion=^v(?<version>.*)$
ARG TERRAFORM_VERSION=1.17.2
# renovate: datasource=pypi depName=uv
ARG UV_VERSION=0.13.10
# renovate: datasource=pypi depName=poetry
ARG POETRY_VERSION=2.5.2
# renovate: datasource=pypi depName=pip-tools
ARG PIP_TOOLS_VERSION=7.7.0

USER root
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# ---------------------------------------------------------------- OS packages
# python3 + venv for the Python tooling, gnupg for the Adoptium repo key.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
         ca-certificates gnupg git-lfs openssh-client xz-utils \
         python3 python3-venv python3-pip \
    && rm -rf /var/lib/apt/lists/*

# ------------------------------------------------------------- Java (Temurin)
RUN curl -fsSL https://packages.adoptium.net/artifactory/api/gpg/key/public \
      | gpg --dearmor -o /usr/share/keyrings/adoptium.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/adoptium.gpg] https://packages.adoptium.net/artifactory/deb $(. /etc/os-release && echo "$VERSION_CODENAME") main" \
      > /etc/apt/sources.list.d/adoptium.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends "temurin-${JAVA_MAJOR_VERSION}-jdk" \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s "/usr/lib/jvm/temurin-${JAVA_MAJOR_VERSION}-jdk-${TARGETARCH}" /opt/java
ENV JAVA_HOME=/opt/java

# ----------------------------------------------------------------- Scala (sbt)
# The sbt launcher reads project/build.properties and fetches the sbt version
# that each project needs, so one launcher covers all projects.
RUN curl -fsSLo /tmp/sbt.tgz "https://github.com/sbt/sbt/releases/download/v${SBT_VERSION}/sbt-${SBT_VERSION}.tgz" \
    && curl -fsSL "https://github.com/sbt/sbt/releases/download/v${SBT_VERSION}/sbt-${SBT_VERSION}.tgz.sha256" \
      | awk '{print $1"  /tmp/sbt.tgz"}' | sha256sum -c - \
    && tar -xzf /tmp/sbt.tgz -C /opt \
    && rm /tmp/sbt.tgz

# ------------------------------------------------------------------- Terraform
RUN arch="${TARGETARCH:-amd64}" \
    && base="https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}" \
    && curl -fsSLo /tmp/terraform.zip "${base}/terraform_${TERRAFORM_VERSION}_linux_${arch}.zip" \
    && curl -fsSL "${base}/terraform_${TERRAFORM_VERSION}_SHA256SUMS" \
      | grep "_linux_${arch}.zip$" | awk '{print $1"  /tmp/terraform.zip"}' | sha256sum -c - \
    && unzip -q /tmp/terraform.zip terraform -d /usr/local/bin \
    && rm /tmp/terraform.zip

# --------------------------------------------------------------------- Node.js
RUN arch="$(case "${TARGETARCH:-amd64}" in amd64) echo x64;; *) echo "${TARGETARCH}";; esac)" \
    && file="node-v${NODE_VERSION}-linux-${arch}.tar.xz" \
    && curl -fsSLo "/tmp/${file}" "https://nodejs.org/dist/v${NODE_VERSION}/${file}" \
    && curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/SHASUMS256.txt" \
      | grep " ${file}$" | (cd /tmp && sha256sum -c -) \
    && mkdir -p /opt/node \
    && tar -xJf "/tmp/${file}" -C /opt/node --strip-components=1 \
    && rm "/tmp/${file}"
ENV PATH=/opt/node/bin:/opt/sbt/bin:/opt/python-tools/bin:/opt/java/bin:${PATH}
RUN corepack enable --install-directory /opt/node/bin

# ---------------------------------------------------------------- Python tools
# Separate venv so these tools don't conflict with system packages (PEP 668).
RUN python3 -m venv /opt/python-tools \
    && /opt/python-tools/bin/pip install --no-cache-dir \
         "uv==${UV_VERSION}" "poetry==${POETRY_VERSION}" "pip-tools==${PIP_TOOLS_VERSION}"

# -------------------------------------------------------------------- Renovate
# npm 11 blocks install scripts by default. re2 needs its script to fetch the
# native regex engine Renovate uses; without it Renovate falls back to JS RegExp.
RUN npm install --global --no-fund --no-audit --allow-scripts=re2 "renovate@${RENOVATE_VERSION}" \
    && node -e "require('/opt/node/lib/node_modules/renovate/node_modules/re2')" \
    && npm cache clean --force

# ------------------------------------------------------------ OpenShift setup
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 0755 /usr/local/bin/entrypoint.sh \
    # random UID gets GID 0: make home and passwd writable by group 0
    && chgrp -R 0 /home/runner && chmod -R g=u /home/runner \
    && chmod g+w /etc/passwd \
    # print versions; fails the build if a tool is broken
    && java -version && sbt --script-version && terraform version \
    && node --version && renovate --version \
    && uv --version && poetry --version && pip-compile --version

ENV HOME=/home/runner \
    RENOVATE_BINARY_SOURCE=global \
    RENOVATE_BASE_DIR=/tmp/renovate \
    GRADLE_USER_HOME=/home/runner/.gradle \
    SBT_OPTS="-Duser.home=/home/runner" \
    npm_config_cache=/tmp/npm-cache

# 1001 is the upstream "runner" user. OpenShift replaces it with a random UID.
USER 1001
WORKDIR /home/runner
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["/home/runner/run.sh"]
