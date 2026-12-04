import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import get_settings


class EmailDeliveryError(RuntimeError):
    pass


def email_delivery_configured() -> bool:
    settings = get_settings()
    return bool(settings.smtp_host and settings.smtp_from_email)


def send_auth_email(recipient: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not email_delivery_configured():
        raise EmailDeliveryError("SMTP email delivery is not configured.")
    if settings.smtp_use_ssl and settings.smtp_starttls:
        raise EmailDeliveryError("SMTP SSL and STARTTLS cannot both be enabled.")

    message = EmailMessage()
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    smtp_client = smtplib.SMTP_SSL if settings.smtp_use_ssl else smtplib.SMTP
    try:
        with smtp_client(
            settings.smtp_host,
            settings.smtp_port,
            timeout=10,
            **({"context": ssl.create_default_context()} if settings.smtp_use_ssl else {}),
        ) as server:
            if settings.smtp_starttls and not settings.smtp_use_ssl:
                server.starttls(context=ssl.create_default_context())
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password or "")
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        raise EmailDeliveryError("SMTP could not deliver the authentication email.") from error
