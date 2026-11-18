#!/usr/bin/env bash
# Lab 12 -- a GitHub Actions runner inside the course container.  PROVIDED.
#
#   bash labs/lab12/runner.sh install                 # once: download + verify (~140-230 MB)
#   bash labs/lab12/runner.sh register <repo-url> <token>
#   bash labs/lab12/runner.sh run                     # leave this terminal open during the lab
#   bash labs/lab12/runner.sh remove <token>          # at the end of the course
#
# Why a runner HERE, on one team laptop, and not on GitHub's machines:
#   * the data never leaves the laptop -- CI pulls it from /workspace/.dvcstore;
#   * CI runs in the SAME environment as your work (this container, this uv.lock);
#   * "deploy" means this laptop's Docker, which GitHub's machines cannot reach.
# When the course VM arrives, the runner moves there; the workflow does not change.
#
# SECURITY: a self-hosted runner executes whatever a workflow in the repo says, on
# this machine, with this container's Docker access (root-equivalent on the host's
# Docker engine). Register it on a PRIVATE team repo only. Never on a public repo:
# a pull request from a stranger's fork could run code on your laptop.
set -euo pipefail
VERSION=2.337.0
DIR="$HOME/actions-runner"            # the home volume: survives `make down` / `make rebuild`
case "$(uname -m)" in
  aarch64|arm64) ARCH=arm64; SHA=9b1dc70626422526e3c94767cf024896beb15da5342a3f4819bf2feac13e0393 ;;
  x86_64)        ARCH=x64;   SHA=70920811a4f8ad4328818682bca5c6469c1c942fab52448868071d0063816613 ;;
  *) echo "unsupported CPU: $(uname -m)"; exit 1 ;;
esac
[ -n "${AIP2_IN_CONTAINER:-}" ] || { echo "Run this INSIDE the course container (make shell)."; exit 1; }

case "${1:-}" in
  install)
    TGZ="actions-runner-linux-$ARCH-$VERSION.tar.gz"
    mkdir -p "$DIR" && cd "$DIR"
    [ -f "$TGZ" ] || curl -fL --progress-bar --retry 3 -o "$TGZ" "https://github.com/actions/runner/releases/download/v$VERSION/$TGZ"
    # Never run a downloaded binary you have not verified. The hash is GitHub's own,
    # from the release notes of v$VERSION.
    echo "$SHA  $TGZ" | sha256sum -c -
    tar xzf "$TGZ" && rm "$TGZ"
    echo "installed runner $VERSION ($ARCH) in $DIR" ;;
  register)
    [ $# -eq 3 ] || { echo "usage: $0 register https://github.com/<org>/<repo> <token>"; exit 1; }
    cd "$DIR"
    # --labels aip2: the workflow asks for [self-hosted, aip2], so jobs can only land
    # on a runner that has the course environment.
    ./config.sh --unattended --url "$2" --token "$3" --name "aip2-$(hostname)" \
                --labels aip2 --work _work --replace ;;
  run)
    cd "$DIR" && exec ./run.sh ;;
  remove)
    [ $# -eq 2 ] || { echo "usage: $0 remove <token>"; exit 1; }
    cd "$DIR" && ./config.sh remove --token "$2" ;;
  *)
    sed -n 2,7p "$0"; exit 1 ;;
esac
