import httpx

from app.config import get_settings


def send_invitation_email(
    to_email: str,
    org_name: str,
    role: str,
    invited_by: str,
    invitation_id: str,
):
    settings = get_settings()
    api_key = settings.get_brevo_api_key()

    invite_url = f"{settings.frontend_url}/invite?code={invitation_id}"

    httpx.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={"api-key": api_key, "Content-Type": "application/json"},
        json={
            "sender": {"name": "Vizbot", "email": "apurv@vizbot.co"},
            "to": [{"email": to_email}],
            "subject": f"{invited_by} invited you to join {org_name} on Vizbot",
            "htmlContent": (
                f"<h2>You've been invited to {org_name}</h2>"
                f"<p>{invited_by} has invited you to join as <strong>{role}</strong>.</p>"
                f'<p><a href="{invite_url}" style="display:inline-block;padding:12px 24px;'
                f'background:#5B5FC7;color:white;border-radius:8px;text-decoration:none;'
                f'font-weight:600;">Join {org_name}</a></p>'
            ),
        },
        timeout=10,
    )
