#!/bin/sh
set -eu
# Restore to an unused database only.
docker compose exec -T db createdb -U pilot pilot_restore
docker compose exec -T db pg_restore -U pilot --single-transaction -d pilot_restore < "${1:?path to backup}"
docker compose exec -T db psql -U pilot -d pilot_restore -c 'DELETE FROM sessions'
