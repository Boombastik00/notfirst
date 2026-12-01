#!/bin/bash
# чистка docker-мусора на сервере «не первая»
# удаляются ТОЛЬКО неиспользуемые образы старше 48 часов
# тома (база данных db_data, сертификаты caddy) не трогаются никогда
set -euo pipefail

before=$(df --output=avail -B1M / | tail -1 | tr -d ' ')
docker image prune -af --filter 'until=48h' >/dev/null
journalctl --vacuum-size=100M >/dev/null 2>&1 || true
after=$(df --output=avail -B1M / | tail -1 | tr -d ' ')

echo "$(date '+%Y-%m-%d %H:%M') свободно: ${before}M -> ${after}M"
