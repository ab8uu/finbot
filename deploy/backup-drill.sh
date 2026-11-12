#!/usr/bin/env bash
# Prove a backup can be restored: back up, restore into a scratch database,
# and compare every table's row count with the live one. Touches neither the
# live database nor the live blob store. Run it on a schedule; a backup that
# has never been restored is only a hope.
#
# Usage, from the repository root, with the compose stack running:
#   deploy/backup-drill.sh
set -euo pipefail

scratch="finbot_restore_drill"
workdir="$(mktemp -d)"
trap 'rm -rf "${workdir}"; docker compose exec -T postgres dropdb -U finbot --if-exists "${scratch}" >/dev/null' EXIT

deploy/backup.sh "${workdir}" > /dev/null
backup="$(ls -d "${workdir}"/finbot-*)"

docker compose exec -T postgres dropdb -U finbot --if-exists "${scratch}"
docker compose exec -T postgres createdb -U finbot "${scratch}"
SKIP_BLOBS=1 deploy/restore.sh "${backup}" "${scratch}" > /dev/null

count_rows() {
  docker compose exec -T postgres psql -U finbot -d "$1" -At -c "
    select string_agg(t.relname || '=' || (xpath('/row/c/text()',
      query_to_xml(format('select count(*) as c from %I.%I', t.schemaname, t.relname), false, true, '')))[1]::text,
      ' ' order by t.relname)
    from pg_stat_user_tables t"
}

live="$(count_rows finbot)"
restored="$(count_rows "${scratch}")"
if [[ "${live}" != "${restored}" ]]; then
  echo "DRILL FAILED: restored row counts differ"
  diff <(tr ' ' '\n' <<<"${live}") <(tr ' ' '\n' <<<"${restored}") || true
  exit 1
fi
tables="$(tr ' ' '\n' <<<"${live}" | wc -l)"
blob_files="$(tar -tzf "${backup}/blobs.tar.gz" | grep -cv '/$' || true)"
echo "DRILL PASSED: ${tables} tables restored with identical row counts; ${blob_files} blob files archived"
