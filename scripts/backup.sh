#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STAMP="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$ROOT/backups"

tar \
  --exclude=.git \
  --exclude=node_modules \
  --exclude=.venv \
  --exclude=backups \
  -czf "$ROOT/backups/backup-$STAMP.tar.gz" \
  -C "$ROOT" .

echo "Backup created."
