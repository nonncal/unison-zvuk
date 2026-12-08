#!/usr/bin/env bash
# Restore the latest backup into a throwaway compose project, check it, and tear it down:
#   ./infra/restore-drill.sh [backups-dir]     (default /srv/unison-backups)
# Reads the runtime directory from UNISON_RUNTIME (default /srv/unison-runtime). The drill
# project (unison-drill-<time>) has its own volumes and publishes no ports, so the main
# project is never touched. `down -v` runs only against the drill project name.
set -euo pipefail
cd "$(dirname "$0")/.."
RUNTIME="${UNISON_RUNTIME:-/srv/unison-runtime}"
BACKUPS="${1:-/srv/unison-backups}"
MAIN_PROJECT="${UNISON_PROJECT:-unison}"
PROJECT="unison-drill-$(date +%H%M%S)"
case "$PROJECT" in unison-drill-*) ;; *) echo "refusing project name $PROJECT" >&2; exit 1 ;; esac
[ "$PROJECT" != "$MAIN_PROJECT" ] || { echo "drill project equals main project" >&2; exit 1; }

# Set names are sortable timestamps, so the last one with a manifest is the newest.
LATEST=""
for dir in "$BACKUPS"/*/; do
  [ -f "${dir}manifest.json" ] && LATEST="${dir%/}"
done
[ -n "$LATEST" ] || { echo "no backup sets with manifest.json in $BACKUPS" >&2; exit 1; }
echo "Drill project: $PROJECT, backup: $LATEST"

COMPOSE=(docker compose --env-file "$RUNTIME/compose.env" -p "$PROJECT"
  -f compose.yaml -f compose.app.yaml -f infra/compose.drill.yaml)

cleanup() {
  echo "Tearing down $PROJECT"
  "${COMPOSE[@]}" down -v --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT

START=$SECONDS
python3 infra/backup.py --env-file "$RUNTIME/compose.env" --project "$PROJECT" \
  --extra-file infra/compose.drill.yaml restore "$LATEST"
RESTORED=$SECONDS

"${COMPOSE[@]}" up -d --wait api
STARTED=$SECONDS

echo "Readiness:"
"${COMPOSE[@]}" exec -T api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health/ready').read().decode())"

echo "Row counts (public tables):"
"${COMPOSE[@]}" exec -T postgres sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At' <<'SQL'
SELECT table_name || ': ' || (xpath('/row/c/text()',
  query_to_xml(format('select count(*) as c from %I.%I', table_schema, table_name), false, true, '')))[1]::text
FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY 1;
SQL
echo "Audio files in restored volume:"
"${COMPOSE[@]}" run --rm --no-deps -T audio-archive -c \
  "import os; print(sum(len(f) for _, _, f in os.walk('/data')))"
DONE=$SECONDS

echo "Timings: restore $((RESTORED - START))s, start+ready $((STARTED - RESTORED))s, checks $((DONE - STARTED))s"
echo "Estimated RTO (data restore + start, excluding provisioning a server): $((STARTED - START))s"
