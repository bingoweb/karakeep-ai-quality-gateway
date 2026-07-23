#!/usr/bin/env bash
set -euo pipefail

INSTALL_DIR="${INSTALL_DIR:-/srv/stacks/karakeep-ai-gateway}"
REMOVE_FILES=0
REMOVE_AUTOMATION=0

while (($#)); do
  case "$1" in
    --remove-files) REMOVE_FILES=1 ;;
    --remove-list-automation) REMOVE_AUTOMATION=1 ;;
    -h|--help)
      echo "Usage: sudo ./scripts/uninstall.sh [--remove-files] [--remove-list-automation]"
      exit 0
      ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

if [[ ${EUID:-$(id -u)} -ne 0 ]]; then
  echo "Run as root." >&2
  exit 1
fi

if [[ -f "$INSTALL_DIR/docker-compose.yml" ]]; then
  (cd "$INSTALL_DIR" && docker compose down) || true
fi

if ((REMOVE_AUTOMATION)); then
  systemctl disable --now karakeep-list-automation.timer 2>/dev/null || true
  rm -f /etc/systemd/system/karakeep-list-automation.timer
  rm -f /etc/systemd/system/karakeep-list-automation.service
  rm -f /usr/local/sbin/karakeep-list-automation.py
  systemctl daemon-reload
  echo "API key directory was preserved intentionally: /etc/karakeep-list-automation"
fi

if ((REMOVE_FILES)); then
  case "$INSTALL_DIR" in
    /srv/stacks/karakeep-ai-gateway|/opt/karakeep-ai-quality-gateway)
      rm -rf -- "$INSTALL_DIR"
      ;;
    *)
      echo "Refusing to recursively delete nonstandard INSTALL_DIR: $INSTALL_DIR" >&2
      exit 1
      ;;
  esac
fi

echo "Karakeep, its database, and its volumes were not modified."
