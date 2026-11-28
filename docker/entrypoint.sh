#!/usr/bin/env bash
# OpenShift starts containers with a random UID that has no /etc/passwd entry.
# git, ssh, Java (user.home) and Python (getpass) need one, so add it here.
set -euo pipefail

if ! whoami >/dev/null 2>&1; then
  if [ -w /etc/passwd ]; then
    echo "runner:x:$(id -u):0:runner:${HOME:-/home/runner}:/bin/bash" >> /etc/passwd
  fi
fi

exec "$@"
