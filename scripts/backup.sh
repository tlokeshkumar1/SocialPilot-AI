#!/bin/sh
set -eu
umask 077
file="pilot-$(date -u +%Y%m%dT%H%M%SZ).bak"
set -C
docker compose exec -T db pg_dump -U pilot -Fc pilot > "$file"
docker compose exec -T db pg_restore -l < "$file" >/dev/null
echo "$file"
