"""Send the backup reminder using the standard library in the backup image."""
from email.message import EmailMessage
import os
import smtplib
import ssl


def main():
    recipient = os.environ.get('BACKUP_NOTIFY_EMAIL', '').strip()
    if not recipient:
        print('No backup notification destination configured.')
        return
    message = EmailMessage()
    message['Subject'] = os.environ.get('BACKUP_EMAIL_SUBJECT', 'Teraka database backup reminder')
    message['From'] = os.environ.get('DEFAULT_FROM_EMAIL', 'webmaster@localhost')
    message['To'] = recipient
    message.set_content(
        'Teraka backup reminder.\n\nLatest local backup: '
        + (os.environ.get('LATEST_BACKUP') or 'No completed backup found')
        + '\nCopy the verified backup to separate secure storage and test restoration.\n'
    )
    backend = os.environ.get('EMAIL_BACKEND', '')
    if backend.endswith('console.EmailBackend'):
        print(message)
        return
    with smtplib.SMTP(os.environ.get('EMAIL_HOST', 'localhost'),
                      int(os.environ.get('EMAIL_PORT', '25')), timeout=20) as smtp:
        if os.environ.get('EMAIL_USE_TLS', 'False').lower() in ('true', '1', 'yes'):
            smtp.starttls(context=ssl.create_default_context())
        username = os.environ.get('EMAIL_HOST_USER')
        if username:
            smtp.login(username, os.environ.get('EMAIL_HOST_PASSWORD', ''))
        smtp.send_message(message)
    print('Monthly backup reminder sent.')


if __name__ == '__main__':
    main()
