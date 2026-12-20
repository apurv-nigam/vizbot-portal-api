"""Register people in Auth0 so an admin-added user can sign in without signing up.

Uses the "VizBot API (user admin)" machine app, which may only read and create users.
Its credentials live in Secrets Manager (settings.auth0_user_admin_secret).
"""
import json
import secrets
import time

import boto3
import httpx

from app.config import get_settings

# The email one-time-code login, and the email + password login.
CODE_CONNECTION = "email"
PASSWORD_CONNECTION = "Username-Password-Authentication"

_token: dict = {}


def _credentials() -> dict:
    s = get_settings()
    client = boto3.Session(profile_name=s.aws_profile or None, region_name=s.aws_region).client("secretsmanager")
    return json.loads(client.get_secret_value(SecretId=s.auth0_user_admin_secret)["SecretString"])


def _access() -> tuple[str, str]:
    """(tenant domain, management API token), reusing the token until shortly before it expires."""
    if _token.get("expires", 0) < time.time() + 60:
        creds = _credentials()
        resp = httpx.post(
            f"https://{creds['domain']}/oauth/token",
            data={
                "grant_type": "client_credentials",
                "client_id": creds["client_id"],
                "client_secret": creds["client_secret"],
                "audience": f"https://{creds['domain']}/api/v2/",
            },
            timeout=10,
        )
        resp.raise_for_status()
        body = resp.json()
        _token.update(domain=creds["domain"], value=body["access_token"], expires=time.time() + body["expires_in"])
    return _token["domain"], _token["value"]


def _create(connection: str, email: str, name: str | None, **extra) -> None:
    domain, token = _access()
    body = {"connection": connection, "email": email, "email_verified": True, **extra}
    if name:
        body["name"] = name
    resp = httpx.post(
        f"https://{domain}/api/v2/users",
        headers={"Authorization": f"Bearer {token}"},
        json=body,
        timeout=10,
    )
    if resp.status_code == 409:
        return  # already registered in this login: nothing to do
    resp.raise_for_status()


def register_user(email: str, name: str | None) -> None:
    """Let this email sign in with an emailed code, or with a password they set via "Forgot password".

    Safe to call again for someone already registered. Raises if Auth0 refuses.
    """
    _create(CODE_CONNECTION, email, name)
    # A random password nobody knows: they choose their own with "Forgot password" if they want one.
    _create(PASSWORD_CONNECTION, email, name, password=secrets.token_urlsafe(24) + "aA1!")
