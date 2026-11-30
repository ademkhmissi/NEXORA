
import os
import smtplib
from email.message import EmailMessage


def send_email(to: str, subject: str, html_content: str):
    smtp_host = os.getenv("SMTP_HOST", "smtp-relay.brevo.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    email_from = os.getenv("EMAIL_FROM")

    if not smtp_user or not smtp_password or not email_from:
        raise RuntimeError("Brevo SMTP environment variables are missing.")

    message = EmailMessage()
    message["From"] = email_from
    message["To"] = to
    message["Subject"] = subject

    message.set_content(
        "Please view this email in an HTML-compatible email client."
    )
    message.add_alternative(html_content, subtype="html")

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(message)

        return {"success": True}

    except (smtplib.SMTPException, OSError, ValueError):
        raise RuntimeError("Could not send email using Brevo SMTP.") from None
