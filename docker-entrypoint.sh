#!/bin/sh
set -eu

PUID="${PUID:-10001}"
PGID="${PGID:-10001}"

avertir() {
  echo "Avertissement : $*" >&2
}

if [ "$(id -u)" = "0" ]; then
  if ! getent group "$PGID" >/dev/null 2>&1; then
    groupadd -o -g "$PGID" "vd${PGID}" || avertir "impossible de creer le groupe ${PGID}"
  fi
  if ! usermod -o -u "$PUID" -g "$PGID" app; then
    avertir "impossible d'appliquer PUID=${PUID} PGID=${PGID}"
  fi
  mkdir -p /cache /videos
  if ! chown -R "$PUID:$PGID" /cache /app; then
    avertir "chown de /cache ou /app impossible"
  fi
  if ! chown -R "$PUID:$PGID" /videos; then
    avertir "chown de /videos impossible (montage Windows ou NTFS). Le service continue."
  fi
  if setpriv --reuid="$PUID" --regid="$PGID" --clear-groups -- true; then
    exec setpriv --reuid="$PUID" --regid="$PGID" --clear-groups -- "$@"
  fi
  avertir "setpriv a echoue, lancement avec l'utilisateur courant"
fi

exec "$@"
