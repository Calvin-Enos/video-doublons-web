#!/bin/sh
set -eu

PUID="${PUID:-10001}"
PGID="${PGID:-10001}"

if [ "$(id -u)" = "0" ]; then
  if ! getent group "$PGID" >/dev/null; then
    groupadd -o -g "$PGID" "vd${PGID}"
  fi
  usermod -o -u "$PUID" -g "$PGID" app
  mkdir -p /cache
  chown -R "$PUID:$PGID" /cache /app
  exec setpriv --reuid="$PUID" --regid="$PGID" --init-groups -- "$@"
fi

exec "$@"
