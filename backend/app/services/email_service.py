import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr


def send_email(to: str, subject: str, html_content: str):
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    gmail_user = os.getenv("GMAIL_USER")
    gmail_app_password = os.getenv("GMAIL_APP_PASSWORD")
    sender_name = os.getenv("EMAIL_SENDER_NAME", "NEXORA")

    if not gmail_user or not gmail_app_password:
        raise RuntimeError("GMAIL_USER or GMAIL_APP_PASSWORD is not configured.")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = formataddr((sender_name, gmail_user))
    msg["To"] = to

    msg.attach(MIMEText(html_content, "html", "utf-8"))

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=20) as server:
                server.login(gmail_user, gmail_app_password)
                server.sendmail(gmail_user, [to], msg.as_string())
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(gmail_user, gmail_app_password)
                server.sendmail(gmail_user, [to], msg.as_string())

        return {"status": "sent", "to": to}

    except smtplib.SMTPAuthenticationError:
        raise RuntimeError(
            "Gmail authentication failed. Use a 16-character Google App Password (not your regular Gmail password)."
        ) from None

    except Exception as error:
        raise RuntimeError(
            f"Could not send email via Gmail SMTP: {str(error)}"
        ) from None