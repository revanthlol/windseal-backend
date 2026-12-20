#!/usr/bin/env bash
set -euo pipefail

# Weekly maintenance: prune stale Docker images and report MariaDB slow query tail.
# Cron (Sunday 04:00):
#   0 4 * * 0 /opt/windseal-backend/infra/scripts/weekly-prune.sh >> /var/log/windseal-prune.log 2>&1

docker image prune -af --filter "until=168h"
df -h /
