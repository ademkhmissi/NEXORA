import os

import httpx

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"


def send_email(to: str, subject: str, html_content: str):
    """Send a transactional email through the Brevo HTTP API.

    Brevo is used instead of SMTP because Render blocks outbound
    SMTP ports (25/465/587) on many plans.

    Environment variables:
      BREVO_API_KEY       Brevo API key (xkeysib-...)
      EMAILS_FROM_EMAIL   Sender email, must be validated in Brevo
      EMAILS_FROM_NAME    Sender display name (default: NEXORA)
    """
    api_key = os.getenv("BREVO_API_KEY")
    sender_email = os.getenv("EMAILS_FROM_EMAIL")
    sender_name = os.getenv("EMAILS_FROM_NAME", "NEXORA")

    if not api_key:
        raise RuntimeError("BREVO_API_KEY is not configured.")
    if not sender_email:
        raise RuntimeError("EMAILS_FROM_EMAILS is not configured.")

    payload = {
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": to}],
        "subject": subject,
        "htmlContent": html_content,
    }
    headers = {
        "api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        response = httpx.post(
            BREVO_API_URL,
            json=payload,
            headers=headers,
            timeout=20.0,
        )
    except httpx.TimeoutException:
        raise RuntimeError("Brevo request timed out.") from None
    except httpx.HTTPError as error:
        raise RuntimeError(
            f"Could not reach Brevo API: {error.__class__.__name__}"
        ) from None

    if response.status_code in (200, 201):
        message_id = None
        try:
            message_id = response.json().get("messageId")
        except ValueError:
            pass
        return {"status": "sent", "to": to, "message_id": message_id}

    if response.status_code in (401, 403):
        raise RuntimeError(
            "Brevo authentication failed. Check BREVO_API_KEY and that the "
            "sender email is validated in Brevo."
        )

    try:
        detail = response.json().get("message", response.text)
    except ValueError:
        detail = response.text
    raise RuntimeError(f"Brevo error {response.status_code}: {detail}")
