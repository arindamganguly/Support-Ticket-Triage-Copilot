from abc import ABC, abstractmethod
from email.message import EmailMessage
from email.utils import formataddr
import html
import smtplib
import ssl

from app.core.config import Settings


class EmailDeliveryError(Exception):
    """Raised when an email cannot be delivered safely."""


class EmailService(ABC):
    """Abstraction for transactional email delivery."""

    @abstractmethod
    def send_verification_otp(
        self,
        to_email: str,
        user_name: str,
        otp: str,
        expiry_minutes: int,
    ) -> None:
        """Send an email verification OTP to the recipient."""


def build_verification_email_bodies(
    user_name: str,
    otp: str,
    expiry_minutes: int,
) -> tuple[str, str, str]:
    """Build (subject, plain_text, html_body) for the verification email."""
    safe_name = " ".join(user_name.split()) or "there"
    first_name = safe_name.split(" ")[0]
    escaped_first_name = html.escape(first_name)
    escaped_otp = html.escape(otp)

    subject = "Verify your email for Support Ticket Triage Copilot"

    plain_text = (
        f"Hello {first_name},\n\n"
        "Thanks for creating an account with Support Ticket Triage Copilot.\n\n"
        f"Your email verification code is: {otp}\n\n"
        f"This code expires in {expiry_minutes} minutes. For your security, do not share it with anyone.\n\n"
        "If you did not create this account, you can ignore this email.\n\n"
        "Support Ticket Triage Copilot Team"
    )

    html_body = f"""<!DOCTYPE html>
<html lang="en">
  <body style="margin:0;padding:24px;background-color:#f8fafc;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#0f172a;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:540px;margin:0 auto;background-color:#ffffff;border:1px solid #e2e8f0;border-radius:12px;">
      <tr>
        <td style="padding:28px 28px 20px 28px;border-bottom:1px solid #e2e8f0;">
          <div style="font-size:16px;font-weight:700;color:#0f172a;">Support Ticket Triage Copilot</div>
          <div style="margin-top:4px;font-size:13px;color:#64748b;">Email Address Verification</div>
        </td>
      </tr>
      <tr>
        <td style="padding:24px 28px;">
          <p style="margin:0 0 14px 0;font-size:15px;line-height:1.5;color:#0f172a;">Hello {escaped_first_name},</p>
          <p style="margin:0 0 18px 0;font-size:14px;line-height:1.6;color:#334155;">
            Thanks for creating an account with Support Ticket Triage Copilot. Enter the six-digit verification code below to verify your email address:
          </p>
          <div style="margin:0 0 20px 0;padding:16px 20px;background-color:#f1f5f9;border:1px solid #cbd5e1;border-radius:10px;text-align:center;">
            <span style="font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:28px;font-weight:700;letter-spacing:6px;color:#1d4ed8;">{escaped_otp}</span>
          </div>
          <p style="margin:0 0 12px 0;font-size:13px;line-height:1.5;color:#475569;">
            This code expires in <strong>{expiry_minutes} minutes</strong>. For your security, do not share it with anyone.
          </p>
          <p style="margin:0;font-size:13px;line-height:1.5;color:#64748b;">
            If you did not create this account, you can safely ignore this email.
          </p>
        </td>
      </tr>
      <tr>
        <td style="padding:16px 28px;background-color:#f8fafc;border-top:1px solid #e2e8f0;border-radius:0 0 12px 12px;font-size:12px;color:#64748b;">
          Support Ticket Triage Copilot Team
        </td>
      </tr>
    </table>
  </body>
</html>"""

    return subject, plain_text, html_body


class SMTPEmailService(EmailService):
    """SMTP email delivery service using TLS/STARTTLS."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def send_verification_otp(
        self,
        to_email: str,
        user_name: str,
        otp: str,
        expiry_minutes: int,
    ) -> None:
        if not self._settings.has_smtp_config:
            raise EmailDeliveryError("Email delivery is not configured on the server.")

        subject, plain_text, html_body = build_verification_email_bodies(
            user_name=user_name,
            otp=otp,
            expiry_minutes=expiry_minutes,
        )

        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = formataddr(
            (self._settings.smtp_from_name, self._settings.smtp_from_email)
        )
        message["To"] = to_email
        message.set_content(plain_text)
        message.add_alternative(html_body, subtype="html")

        host = self._settings.smtp_host.strip()
        port = self._settings.smtp_port
        username = self._settings.smtp_username.strip()
        password = self._settings.smtp_password

        try:
            if self._settings.smtp_use_tls and port == 465:
                context = ssl.create_default_context()
                with smtplib.SMTP_SSL(host, port, timeout=10, context=context) as server:
                    if username and password:
                        server.login(username, password)
                    server.send_message(message)
            else:
                with smtplib.SMTP(host, port, timeout=10) as server:
                    server.ehlo()
                    if self._settings.smtp_use_tls:
                        context = ssl.create_default_context()
                        server.starttls(context=context)
                        server.ehlo()
                    if username and password:
                        server.login(username, password)
                    server.send_message(message)
        except (smtplib.SMTPException, OSError, TimeoutError) as exc:
            raise EmailDeliveryError("Unable to send verification email right now.") from exc
