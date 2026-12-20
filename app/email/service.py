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


def _send(to: list[dict], subject: str, html: str):
    """Send one email through Brevo. `to` is a list of {"email": ..., "name": ...}."""
    settings = get_settings()
    resp = httpx.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={"api-key": settings.get_brevo_api_key(), "Content-Type": "application/json"},
        json={"sender": {"name": "Vizbot", "email": "apurv@vizbot.co"}, "to": to, "subject": subject, "htmlContent": html},
        timeout=10,
    )
    resp.raise_for_status()


def _job_details(site: str | None, task: str, due: str | None, instructions: str | None) -> str:
    """The job's facts as a small table; every value is escaped."""
    from html import escape

    rows = [("Site", site), ("Task", task), ("Due", due or "No due date")]
    cells = "".join(
        f'<tr><td style="padding:4px 16px 4px 0;color:#6B7280;">{label}</td>'
        f'<td style="padding:4px 0;font-weight:600;color:#111827;">{escape(value)}</td></tr>'
        for label, value in rows if value
    )
    text = f'<table style="border-collapse:collapse;font-size:15px;">{cells}</table>'
    if instructions:
        text += (
            '<p style="margin:16px 0 4px;color:#6B7280;font-size:14px;">Instructions</p>'
            f'<p style="margin:0;white-space:pre-wrap;font-size:15px;color:#111827;">{escape(instructions)}</p>'
        )
    return text


def send_job_created_emails(
    *,
    technician: dict,
    managers: list[dict],
    site: str | None,
    task: str,
    due: str | None,
    instructions: str | None,
    created_by: str,
    job_url: str,
):
    """Tell the technician they have a new job, and the managers that it was created and assigned.

    `technician` and each manager are {"email": ..., "name": ...}. Raises if an email could not be sent.
    """
    from html import escape

    what = " — ".join(x for x in (site, task) if x)
    details = _job_details(site, task, due, instructions)
    tech_name = technician.get("name") or technician["email"]
    wrap = '<div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:560px;">{}</div>'

    _send(
        [technician],
        f"New job assigned: {what}",
        wrap.format(
            f'<h2 style="margin:0 0 8px;font-size:20px;color:#111827;">You have a new job</h2>'
            f'<p style="margin:0 0 16px;font-size:15px;color:#374151;">{escape(created_by)} assigned this job to you.</p>'
            f"{details}"
            '<p style="margin:20px 0 0;font-size:15px;color:#374151;">Open the VizBot Field app to start it.</p>'
        ),
    )
    if managers:
        _send(
            managers,
            f"Job assigned to {tech_name}: {what}",
            wrap.format(
                f'<h2 style="margin:0 0 8px;font-size:20px;color:#111827;">Job created and assigned</h2>'
                f'<p style="margin:0 0 16px;font-size:15px;color:#374151;">{escape(created_by)} created this job '
                f"and assigned it to <strong>{escape(tech_name)}</strong>.</p>"
                f"{details}"
                f'<p style="margin:20px 0 0;"><a href="{escape(job_url)}" style="display:inline-block;padding:10px 20px;'
                'background:#3B6FC0;color:#fff;border-radius:8px;text-decoration:none;font-weight:600;">View job</a></p>'
            ),
        )


def send_job_submitted_email(
    *,
    managers: list[dict],
    technician: str,
    site: str | None,
    task: str,
    due: str | None,
    job_url: str,
):
    """Tell the managers the technician has submitted the job. Raises if it could not be sent."""
    from html import escape

    what = " — ".join(x for x in (site, task) if x)
    _send(
        managers,
        f"Job submitted by {technician}: {what}",
        '<div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:560px;">'
        '<h2 style="margin:0 0 8px;font-size:20px;color:#111827;">Job submitted</h2>'
        f'<p style="margin:0 0 16px;font-size:15px;color:#374151;"><strong>{escape(technician)}</strong> '
        "has finished this job and submitted the responses.</p>"
        f"{_job_details(site, task, due, None)}"
        f'<p style="margin:20px 0 0;"><a href="{escape(job_url)}" style="display:inline-block;padding:10px 20px;'
        'background:#3B6FC0;color:#fff;border-radius:8px;text-decoration:none;font-weight:600;">View responses</a></p>'
        "</div>",
    )
