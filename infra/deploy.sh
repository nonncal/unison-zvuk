#!/usr/bin/env bash
# Roll the checked-out version out on a server: ./infra/deploy.sh [git-ref]
# Reads the runtime directory from UNISON_RUNTIME (default /srv/unison-runtime) and the
# compose project from UNISON_PROJECT (default unison).
# Set UNISON_OVERLAY=compose.traefik.yaml on a server where Traefik owns 80/443. Never runs `down -v`.
# A failed `git pull --ff-only` aborts the deploy; pass --allow-pull-failure to continue anyway
# (e.g. a server without a remote). The flag may appear before or after the git ref.
set -euo pipefail
cd "$(dirname "$0")/.."
RUNTIME="${UNISON_RUNTIME:-/srv/unison-runtime}"
PROJECT="${UNISON_PROJECT:-unison}"
export UNISON_PROJECT="$PROJECT"
OVERLAY="${UNISON_OVERLAY:-compose.production.yaml}"
COMPOSE=(docker compose --env-file "$RUNTIME/compose.env" -p "$PROJECT"
  -f compose.yaml -f compose.app.yaml -f "$OVERLAY")

ALLOW_PULL_FAILURE=0
REF=""
for arg in "$@"; do
  case "$arg" in
    --allow-pull-failure) ALLOW_PULL_FAILURE=1 ;;
    -*) echo "Unknown option: $arg" >&2; exit 2 ;;
    *) REF="$arg" ;;
  esac
done

if [ -n "$REF" ]; then
  git fetch --all --tags --quiet
  git checkout --quiet "$REF"
fi
# A detached HEAD (tag or commit) has nothing to pull.
if git symbolic-ref -q HEAD >/dev/null && ! git pull --ff-only --quiet; then
  if [ "$ALLOW_PULL_FAILURE" = 1 ]; then
    echo "WARNING: git pull failed; deploying the current checkout (--allow-pull-failure)" >&2
  else
    echo "ERROR: git pull --ff-only failed; fix it or pass --allow-pull-failure" >&2
    exit 1
  fi
fi
echo "Deploying $(git rev-parse --short HEAD): $(git log -1 --format=%s)"

"${COMPOSE[@]}" config --quiet
"${COMPOSE[@]}" up --build -d --wait
ORIGIN="$(grep -E '^APP_ORIGIN=' "$RUNTIME/compose.env" | cut -d= -f2- | tr -d "'\"")"
# A reverse proxy may need a few seconds to route to the new containers.
curl --fail --silent --show-error --retry 12 --retry-delay 5 --retry-all-errors "$ORIGIN/health/ready" && echo
