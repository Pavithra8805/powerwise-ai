from email.message import EmailMessage

import app.services.auth_email as auth_email
from app.core.config import Settings


def test_smtp_delivery_uses_starttls_authentication_and_message_headers(monkeypatch):
    calls: list[tuple] = []
    sent_messages: list[EmailMessage] = []

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls.append(("connect", host, port, timeout))

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def starttls(self, context):
            calls.append(("starttls", context))

        def login(self, username, password):
            calls.append(("login", username, password))

        def send_message(self, message):
            sent_messages.append(message)

    monkeypatch.setattr(
        auth_email,
        "get_settings",
        lambda: Settings(
            smtp_host="smtp.example",
            smtp_port=587,
            smtp_username="mailer",
            smtp_password="mail-secret",
            smtp_from_email="powerwise@example.com",
            smtp_starttls=True,
        ),
    )
    monkeypatch.setattr(auth_email.smtplib, "SMTP", FakeSMTP)

    auth_email.send_auth_email(
        "user@example.com",
        "Verify account",
        "Open the verification link.",
    )

    assert calls[0] == ("connect", "smtp.example", 587, 10)
    assert calls[1][0] == "starttls"
    assert calls[2] == ("login", "mailer", "mail-secret")
    assert len(sent_messages) == 1
    assert sent_messages[0]["From"] == "powerwise@example.com"
    assert sent_messages[0]["To"] == "user@example.com"
    assert sent_messages[0]["Subject"] == "Verify account"
    assert sent_messages[0].get_content().strip() == "Open the verification link."
