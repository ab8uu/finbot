#!/usr/bin/env bash
# Back up everything FinBot cannot rebuild: the PostgreSQL database and the
# encrypted blob store (uploaded documents, imported record files).
#
# Qdrant and Neo4j are NOT backed up: the knowledge base is rebuilt from the
# versioned corpus in backend/corpus by `python -m finbot.jobs.publish_knowledge_base`,
# with deterministic ids, so stored citations still resolve after a rebuild.
#
# The backup is useless without the keys it was encrypted under: keep
# FINBOT_DOCUMENT_MASTER_KEY and FINBOT_IDENTIFIER_HMAC_KEY (the root .env) in a
# password manager or secret store, never next to the backup.
#
# Usage, from the repository root, with the compose stack running:
#   deploy/backup.sh [target-directory]        (default: backups/)
#   FINBOT_BLOB_DIR=backend/var/blobs deploy/backup.sh   (blobs on the host, not a volume)
set -euo pipefail

target_root="${1:-backups}"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="${target_root}/finbot-${stamp}"
mkdir -p "${target}"

echo "database -> ${target}/postgres.dump"
docker compose exec -T postgres pg_dump -U finbot -d finbot --format=custom --no-owner \
  > "${target}/postgres.dump"

echo "blobs -> ${target}/blobs.tar.gz"
if [[ -n "${FINBOT_BLOB_DIR:-}" ]]; then
  tar -czf "${target}/blobs.tar.gz" -C "${FINBOT_BLOB_DIR}" .
else
  docker run --rm -v finbot_blob-data:/data:ro -v "$(cd "${target}" && pwd)":/backup alpine:3.20 \
    tar -czf /backup/blobs.tar.gz -C /data .
fi

revision="$(docker compose exec -T postgres psql -U finbot -d finbot -At \
  -c 'select version_num from alembic_version')"
{
  echo "created_utc=${stamp}"
  echo "alembic_revision=${revision}"
  echo "git_commit=$(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
} > "${target}/manifest.txt"
(cd "${target}" && sha256sum postgres.dump blobs.tar.gz manifest.txt > SHA256SUMS)

echo "backup complete: ${target}"
