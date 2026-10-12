import smtplib
from email.message import EmailMessage

from src.admin.config import admin_settings as c


def send_invite(to: str, name: str, org: str, link: str) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = c.SMTP_FROM, to, f"You've been invited to {org}"
    msg.set_content(f"Hi {name},\n\nYou've been added to {org}. Set your password here:\n{link}\n")
    with smtplib.SMTP(c.SMTP_HOST, c.SMTP_PORT, timeout=10) as s:
        s.starttls()
        s.login(c.SMTP_USER, c.SMTP_PASS)
        s.send_message(msg)
