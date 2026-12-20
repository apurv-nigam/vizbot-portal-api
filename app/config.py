import json
from functools import lru_cache

import boto3
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    auth0_domain: str = ""
    auth0_audience: str = ""
    aws_region: str = "eu-west-1"
    aws_profile: str = ""
    db_secret_arn: str = ""
    # A direct connection string (e.g. from Neon) is used instead of DB_SECRET_ARN when set.
    database_url: str = ""
    database_url_unpooled: str = ""
    s3_bucket: str = ""
    # Secrets Manager name of the Auth0 machine app that registers admin-added users.
    auth0_user_admin_secret: str = "dev/annotation-saas/auth0-user-admin"
    brevo_secret_arn: str = ""
    frontend_url: str = "http://localhost:5173"
    environment: str = "dev"
    debug: bool = False

    # extra="ignore": .env may hold other tools' variables (e.g. NEON_BRANCH).
    model_config = {"env_file": ".env", "extra": "ignore"}

    def get_database_url(self) -> str:
        direct = self.database_url_unpooled or self.database_url
        if direct:
            return self._to_asyncpg_url(direct)
        if not self.db_secret_arn:
            raise ValueError("Set DATABASE_URL or DB_SECRET_ARN")
        return self._build_url_from_secret()

    @staticmethod
    def _to_asyncpg_url(url: str) -> str:
        """Turn a standard postgres:// URL into one SQLAlchemy + asyncpg accepts."""
        from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

        parts = urlsplit(url)
        query = dict(parse_qsl(parts.query))
        sslmode = query.pop("sslmode", None)
        query.pop("channel_binding", None)  # asyncpg does not support it
        if sslmode and "ssl" not in query:
            query["ssl"] = sslmode
        return urlunsplit(
            ("postgresql+asyncpg", parts.netloc, parts.path, urlencode(query), "")
        )

    def _build_url_from_secret(self) -> str:
        session = boto3.Session(
            profile_name=self.aws_profile or None,
            region_name=self.aws_region,
        )
        client = session.client("secretsmanager")
        resp = client.get_secret_value(SecretId=self.db_secret_arn)
        secret = json.loads(resp["SecretString"])
        return (
            f"postgresql+asyncpg://{secret['username']}:{secret['password']}"
            f"@{secret['host']}:{secret['port']}/{secret['dbname']}"
        )

    def get_brevo_api_key(self) -> str:
        session = boto3.Session(
            profile_name=self.aws_profile or None,
            region_name=self.aws_region,
        )
        client = session.client("secretsmanager")
        resp = client.get_secret_value(SecretId=self.brevo_secret_arn)
        return json.loads(resp["SecretString"])["api_key"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
