import smtplib
from email.message import EmailMessage

from src.admin.config import admin_settings as c


def invite_body(org: str, name: str, password: str) -> str:
    return f"Company: {org}\nUsername: {name}\nPassword: {password}\n"


def send_invite(to: str, name: str, org: str, password: str) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = c.SMTP_FROM, to, f"You've been invited to {org}"
    msg.set_content(invite_body(org, name, password))
    with smtplib.SMTP(c.SMTP_HOST, c.SMTP_PORT, timeout=10) as s:
        s.starttls()
        s.login(c.SMTP_USER, c.SMTP_PASS)
        s.send_message(msg)
