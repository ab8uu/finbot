#!/usr/bin/env bash
# Restore a backup made by deploy/backup.sh, then rebuild the knowledge base.
#
# DESTRUCTIVE: the target database's FinBot tables and the blob store are
# replaced by the backup's. Stop the api and worker first so nothing writes
# meanwhile. Restore with the same FINBOT_DOCUMENT_MASTER_KEY and
# FINBOT_IDENTIFIER_HMAC_KEY the backup was made under, or nothing decrypts.
#
# Usage, from the repository root, with postgres running:
#   deploy/restore.sh backups/finbot-<stamp> [database]   (default database: finbot)
#   FINBOT_BLOB_DIR=backend/var/blobs deploy/restore.sh ...   (blobs on the host)
set -euo pipefail

source_dir="${1:?usage: deploy/restore.sh <backup-directory> [database]}"
database="${2:-finbot}"

(cd "${source_dir}" && sha256sum --check --quiet SHA256SUMS)
echo "checksums verified; restoring into database '${database}'"

docker compose exec -T postgres pg_restore -U finbot -d "${database}" \
  --clean --if-exists --no-owner --single-transaction < "${source_dir}/postgres.dump"

if [[ "${SKIP_BLOBS:-0}" == "1" ]]; then
  echo "blobs skipped (SKIP_BLOBS=1)"
elif [[ -n "${FINBOT_BLOB_DIR:-}" ]]; then
  mkdir -p "${FINBOT_BLOB_DIR}"
  find "${FINBOT_BLOB_DIR}" -mindepth 1 -delete
  tar -xzf "${source_dir}/blobs.tar.gz" -C "${FINBOT_BLOB_DIR}"
else
  docker run --rm -v finbot_blob-data:/data -v "$(cd "${source_dir}" && pwd)":/backup:ro alpine:3.20 \
    sh -c 'find /data -mindepth 1 -delete && tar -xzf /backup/blobs.tar.gz -C /data'
fi

echo "restore complete. Now rebuild the knowledge base:"
echo "  docker compose run --rm publish-knowledge-base   (or: uv run python -m finbot.jobs.publish_knowledge_base)"
