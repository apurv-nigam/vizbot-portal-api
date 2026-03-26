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
    s3_bucket: str = ""
    brevo_secret_arn: str = ""
    frontend_url: str = "http://localhost:5173"
    environment: str = "dev"
    debug: bool = False

    model_config = {"env_file": ".env"}

    def get_database_url(self) -> str:
        if not self.db_secret_arn:
            raise ValueError("DB_SECRET_ARN must be set")
        return self._build_url_from_secret()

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
