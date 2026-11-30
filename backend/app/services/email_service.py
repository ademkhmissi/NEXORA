
import os
import json
import urllib.request
import urllib.error


RESEND_API_URL = "https://api.resend.com/emails"


def send_email(to: str, subject: str, html_content: str):
    api_key = os.getenv("RESEND_API_KEY")
    email_from = os.getenv("EMAIL_FROM")

    if not api_key:
        raise RuntimeError("RESEND_API_KEY is not configured.")

    if not email_from:
        raise RuntimeError("EMAIL_FROM is not configured.")

    payload = {
        "from": email_from,
        "to": [to],
        "subject": subject,
        "html": html_content
    }

    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        RESEND_API_URL,
        data=data,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
            return result

    except urllib.error.HTTPError as error:
        raise RuntimeError(
            f"Email provider rejected the request (HTTP {error.code})."
        ) from None

    except urllib.error.URLError:
        raise RuntimeError(
            "Could not connect to the email provider."
        ) from None
