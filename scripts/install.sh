#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALL_DIR="${INSTALL_DIR:-/srv/stacks/karakeep-ai-gateway}"
INSTALL_AUTOMATION=0
START_GATEWAY=0

usage() {
  cat <<USAGE
Usage: sudo ./scripts/install.sh [--with-list-automation] [--start]

Environment:
  INSTALL_DIR=/srv/stacks/karakeep-ai-gateway

The script never edits the Karakeep stack and never asks for or writes an API
key. Configure Karakeep and the root-only API key separately.
USAGE
}

while (($#)); do
  case "$1" in
    --with-list-automation) INSTALL_AUTOMATION=1 ;;
    --start) START_GATEWAY=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
  echo "Run as root: sudo ./scripts/install.sh" >&2
  exit 1
fi

install -d -m 0755 "$INSTALL_DIR"
if [[ -f "$INSTALL_DIR/app.py" ]]; then
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  install -d -m 0755 "$INSTALL_DIR/backups"
  tar --exclude='./backups' -czf \
    "$INSTALL_DIR/backups/package-before-install.${stamp}.tar.gz" \
    -C "$INSTALL_DIR" .
  echo "Backed up the previous package before overwriting files."
fi
for path in app.py Dockerfile docker-compose.yml requirements.txt .env.example \
  README.md README.tr.md LICENSE NOTICE.md SECURITY.md CHANGELOG.md; do
  install -m 0644 "$ROOT/$path" "$INSTALL_DIR/$path"
done
for directory in docs scripts tests list-automation systemd; do
  rm -rf "$INSTALL_DIR/$directory"
  cp -a "$ROOT/$directory" "$INSTALL_DIR/$directory"
done
find "$INSTALL_DIR/scripts" -type f -name '*.sh' -exec chmod 0755 {} +

if [[ ! -e "$INSTALL_DIR/.env" ]]; then
  install -m 0600 "$ROOT/.env.example" "$INSTALL_DIR/.env"
  echo "Created $INSTALL_DIR/.env; review it before starting."
else
  echo "Preserved existing $INSTALL_DIR/.env"
fi

if ((INSTALL_AUTOMATION)); then
  install -m 0755 "$ROOT/list-automation/karakeep-list-automation.py" \
    /usr/local/sbin/karakeep-list-automation.py
  install -m 0644 "$ROOT/systemd/karakeep-list-automation.service" \
    /etc/systemd/system/karakeep-list-automation.service
  install -m 0644 "$ROOT/systemd/karakeep-list-automation.timer" \
    /etc/systemd/system/karakeep-list-automation.timer
  install -d -m 0700 /etc/karakeep-list-automation
  systemctl daemon-reload
  echo "Automation installed but not enabled. Create the 0600 API-key file, run the service once, then enable the timer."
fi

if ((START_GATEWAY)); then
  cd "$INSTALL_DIR"
  docker compose up -d --build
fi

echo "Installed gateway files in $INSTALL_DIR"
echo "This script did not modify Karakeep configuration or databases."
