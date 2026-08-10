#!/bin/sh
set -eu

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

  echo "Creating PostgreSQL backup: $file"
  pg_dump -Fc -f "$file"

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
  python manage.py shell -c "
import os
from django.conf import settings
from django.core.mail import send_mail

recipient = os.environ['BACKUP_NOTIFY_EMAIL']
latest_backup = os.environ.get('LATEST_BACKUP') or 'No backup file found yet'
backup_dir = os.environ.get('BACKUP_DIR', '/backups')

subject = os.environ.get('BACKUP_EMAIL_SUBJECT', 'Teraka database backup reminder')
message = f'''Hello,

This is the monthly Teraka backup reminder.

Latest local backup:
{latest_backup}

Please copy the latest backup from {backup_dir} to separate storage, for example an external disk, another server, or secure cloud storage.

Do not keep the only backup on the same server as the database.
'''

send_mail(
    subject,
    message,
    getattr(settings, 'DEFAULT_FROM_EMAIL', None),
    [recipient],
    fail_silently=False,
)
print(f'Monthly backup reminder sent to {recipient}')
"
}

echo "Backup scheduler started."
echo "Weekly backup weekday: $BACKUP_WEEKDAY; monthly reminder day: $MONTHLY_REMINDER_DAY"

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

  if [ "$day_of_month" = "$MONTHLY_REMINDER_DAY" ] && [ ! -f "$monthly_marker" ]; then
    send_monthly_notification && touch "$monthly_marker"
  fi

  sleep "$CHECK_INTERVAL_SECONDS"
done
