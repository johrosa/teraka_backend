#!/bin/sh
set -eu
umask 077

BACKUP_DIR="${BACKUP_DIR:-/backups}"
STATE_DIR="${BACKUP_STATE_DIR:-$BACKUP_DIR/.state}"
BACKUP_PREFIX="${BACKUP_PREFIX:-teraka}"
BACKUP_RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-90}"
BACKUP_WEEKDAY="${BACKUP_WEEKDAY:-7}"
MONTHLY_REMINDER_DAY="${MONTHLY_REMINDER_DAY:-1}"
CHECK_INTERVAL_SECONDS="${CHECK_INTERVAL_SECONDS:-3600}"

mkdir -p "$BACKUP_DIR" "$STATE_DIR"

run_backup() {
  timestamp="$(date +%Y-%m-%d_%H-%M-%S)"
  file="$BACKUP_DIR/${BACKUP_PREFIX}_${timestamp}.dump"
  partial="$file.partial"

  echo "Creating PostgreSQL backup: $file"
  # A failed dump must never look like a finished backup or create a success marker.
  if ! pg_dump -Fc -f "$partial"; then
    rm -f "$partial"
    echo "Backup failed; no completed dump published." >&2
    return 1
  fi
  if [ ! -s "$partial" ] || ! pg_restore --list "$partial" >/dev/null; then
    rm -f "$partial"
    echo "Backup archive verification failed." >&2
    return 1
  fi
  mv "$partial" "$file" || return 1

  find "$BACKUP_DIR" -maxdepth 1 -name "${BACKUP_PREFIX}_*.dump" -mtime +"$BACKUP_RETENTION_DAYS" -delete
  echo "Backup complete: $file"
}

send_monthly_notification() {
  latest_backup="$(find "$BACKUP_DIR" -maxdepth 1 -name "${BACKUP_PREFIX}_*.dump" -type f | sort | tail -n 1)"

  if [ -z "${BACKUP_NOTIFY_EMAIL:-}" ]; then
    echo "BACKUP_NOTIFY_EMAIL is not set; skipping monthly email reminder."
    return 0
  fi

  export LATEST_BACKUP="$latest_backup"
  python3 scripts/backup_notification.py
}

echo "Backup scheduler started."
echo "Weekly backup weekday: $BACKUP_WEEKDAY; monthly reminder day: $MONTHLY_REMINDER_DAY"

if [ "${1:-}" = "--once" ]; then
  run_backup
  exit $?
fi

while true; do
  today="$(date +%Y-%m-%d)"
  weekday="$(date +%u)"
  day_of_month="$(date +%d)"
  month="$(date +%Y-%m)"

  weekly_marker="$STATE_DIR/weekly_$today.done"
  monthly_marker="$STATE_DIR/monthly_$month.done"

  if [ "$weekday" = "$BACKUP_WEEKDAY" ] && [ ! -f "$weekly_marker" ]; then
    run_backup && touch "$weekly_marker"
  fi

  if [ "$day_of_month" -eq "$MONTHLY_REMINDER_DAY" ] && [ ! -f "$monthly_marker" ]; then
    send_monthly_notification && touch "$monthly_marker"
  fi

  sleep "$CHECK_INTERVAL_SECONDS"
done
