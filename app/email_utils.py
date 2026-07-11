"""Email delivery. When SMTP is configured, mail is sent over TLS. Otherwise
messages are written to uploads/_outbox as .eml files so the workflow is fully
testable in local development without an SMTP server."""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path

from .config import settings

OUTBOX = settings.UPLOAD_DIR / "_outbox"


def _build_message(to: str, subject: str, html: str, attachment: Path | None = None) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to
    msg["Date"] = formatdate(localtime=True)
    # Plain-text fallback derived crudely from the HTML.
    text = html.replace("<br>", "\n").replace("</p>", "\n")
    for tag in ("<p>", "<b>", "</b>", "<strong>", "</strong>", "<div>", "</div>", "<h2>", "</h2>"):
        text = text.replace(tag, "")
    msg.set_content(text.strip())
    msg.add_alternative(_wrap_html(subject, html), subtype="html")
    if attachment and attachment.exists():
        data = attachment.read_bytes()
        msg.add_attachment(data, maintype="application", subtype="pdf",
                           filename=attachment.name)
    return msg


def _wrap_html(title: str, body: str) -> str:
    return f"""\
<!doctype html><html><body style="margin:0;background:#f4f5f7;font-family:Arial,Helvetica,sans-serif;color:#1a1a1a;">
  <div style="max-width:560px;margin:24px auto;background:#fff;border:1px solid #e5e7eb;border-radius:14px;overflow:hidden;">
    <div style="background:#D31820;padding:20px 28px;">
      <span style="color:#fff;font-size:20px;font-weight:800;letter-spacing:.3px;">Qarshi Industries</span>
      <div style="color:#ffd9db;font-size:12px;margin-top:2px;">HR Document System</div>
    </div>
    <div style="padding:28px;line-height:1.6;font-size:15px;">{body}</div>
    <div style="padding:16px 28px;border-top:1px solid #eee;color:#8a8f98;font-size:12px;">
      This is an automated message from the Qarshi HR Document System.
    </div>
  </div>
</body></html>"""


def send_email(to: str, subject: str, html: str, attachment: Path | None = None) -> bool:
    """Returns True if the message was accepted for delivery (or written to the
    local outbox). Never raises — email failures must not break the workflow."""
    msg = _build_message(to, subject, html, attachment)
    if not settings.smtp_configured:
        OUTBOX.mkdir(parents=True, exist_ok=True)
        safe = subject.replace(" ", "_").replace("/", "-")[:60]
        path = OUTBOX / f"{formatdate(localtime=True).replace(':','-').replace(',','')}_{safe}.eml"
        path.write_bytes(bytes(msg))
        print(f"[email] SMTP not configured — wrote {path}")
        return True
    try:
        context = ssl.create_default_context()
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as server:
            if settings.SMTP_USE_TLS:
                server.starttls(context=context)
            if settings.SMTP_USER:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        print(f"[email] sent to {to}: {subject}")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[email] FAILED to send to {to}: {exc}")
        return False


# --- Templated messages --------------------------------------------------
def send_verification_email(to: str, name: str, link: str) -> bool:
    body = (
        f"<h2 style='margin:0 0 12px;font-size:20px;'>Confirm your email</h2>"
        f"<p>Hi {name or 'there'},</p>"
        f"<p>Welcome to the Qarshi HR onboarding portal. Confirm your email address to "
        f"start uploading your documents.</p>"
        f"<p style='margin:24px 0;'><a href='{link}' "
        f"style='background:#D31820;color:#fff;text-decoration:none;padding:12px 22px;"
        f"border-radius:8px;font-weight:700;display:inline-block;'>Confirm email</a></p>"
        f"<p style='color:#6b7280;font-size:13px;'>If the button doesn't work, paste this link:<br>{link}</p>"
    )
    return send_email(to, "Confirm your email — Qarshi HR", body)


def send_hr_submission_email(hr_to: str, candidate_name: str, candidate_email: str,
                             review_link: str, pdf: Path | None) -> bool:
    body = (
        f"<h2 style='margin:0 0 12px;font-size:20px;'>New file submitted for verification</h2>"
        f"<p><b>{candidate_name}</b> ({candidate_email}) has completed their document "
        f"upload and applied for verification.</p>"
        f"<p>The compiled document set is attached as a single PDF. Review the file and "
        f"record your decision in the portal.</p>"
        f"<p style='margin:24px 0;'><a href='{review_link}' "
        f"style='background:#D31820;color:#fff;text-decoration:none;padding:12px 22px;"
        f"border-radius:8px;font-weight:700;display:inline-block;'>Open verification portal</a></p>"
    )
    return send_email(hr_to, f"Verification request — {candidate_name}", body, attachment=pdf)


def send_candidate_response_email(to: str, name: str, status_label: str,
                                  note_body: str, link: str) -> bool:
    body = (
        f"<h2 style='margin:0 0 12px;font-size:20px;'>Update on your document verification</h2>"
        f"<p>Hi {name or 'there'},</p>"
        f"<p>Your submission status is now: <b style='color:#D31820;'>{status_label}</b>.</p>"
        f"<div style='background:#f8f9fa;border:1px solid #eee;border-radius:10px;padding:14px 16px;margin:14px 0;'>"
        f"<div style='font-size:12px;color:#6b7280;text-transform:uppercase;letter-spacing:.5px;margin-bottom:6px;'>"
        f"Note from HR</div>{note_body}</div>"
        f"<p style='margin:24px 0;'><a href='{link}' "
        f"style='background:#D31820;color:#fff;text-decoration:none;padding:12px 22px;"
        f"border-radius:8px;font-weight:700;display:inline-block;'>View your dashboard</a></p>"
    )
    return send_email(to, "Verification update — Qarshi HR", body)
