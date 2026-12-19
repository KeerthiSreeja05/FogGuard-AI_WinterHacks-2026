"""Centralized AWS configuration loader for optional cloud integrations.

All AWS integrations are disabled by default so local SQLite/FastAPI development
continues to work with zero AWS credentials or boto3 installed.
"""

from __future__ import annotations

import os


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class AwsSettings:
    """Environment-driven settings for optional AWS cloud services."""

    @property
    def region(self) -> str:
        return os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"

    @property
    def aws_enabled(self) -> bool:
        return _as_bool(os.getenv("AWS_ENABLED"), default=False)

    # Amazon S3
    @property
    def s3_bucket(self) -> str:
        return os.getenv("S3_BUCKET_NAME", "").strip()

    @property
    def s3_prefix(self) -> str:
        return os.getenv("S3_KEY_PREFIX", "fogguard").strip().strip("/")

    @property
    def s3_enabled(self) -> bool:
        return _as_bool(os.getenv("S3_ENABLED"), default=bool(self.s3_bucket)) and bool(self.s3_bucket)

    @property
    def s3_presign_ttl_seconds(self) -> int:
        raw = os.getenv("S3_PRESIGN_TTL_SECONDS", "3600")
        try:
            return max(60, min(604800, int(raw)))
        except ValueError:
            return 3600

    # Amazon CloudWatch
    @property
    def cloudwatch_namespace(self) -> str:
        return os.getenv("CLOUDWATCH_NAMESPACE", "FogGuardAI").strip() or "FogGuardAI"

    @property
    def cloudwatch_log_group(self) -> str:
        return os.getenv("CLOUDWATCH_LOG_GROUP", "/fogguard-ai/backend").strip()

    @property
    def cloudwatch_enabled(self) -> bool:
        return _as_bool(os.getenv("CLOUDWATCH_ENABLED"), default=False)

    # AWS IoT Core
    @property
    def iot_endpoint(self) -> str:
        return os.getenv("AWS_IOT_ENDPOINT", "").strip()

    @property
    def iot_topic_prefix(self) -> str:
        return os.getenv("AWS_IOT_TOPIC_PREFIX", "fogguard").strip().strip("/")

    @property
    def iot_enabled(self) -> bool:
        return _as_bool(os.getenv("AWS_IOT_ENABLED"), default=False) and bool(self.iot_endpoint)

    def boto3_available(self) -> bool:
        try:
            import boto3  # noqa: F401

            return True
        except ImportError:
            return False

    def database_engine(self) -> str:
        db_url = os.getenv("DATABASE_URL", "sqlite:///./fogguard.db").strip().lower()
        if db_url.startswith(("postgres://", "postgresql://", "postgresql+")):
            return "postgresql"
        if db_url.startswith("mysql"):
            return "mysql"
        return "sqlite"

    def status_summary(self) -> dict[str, object]:
        db_engine = self.database_engine()
        any_service_configured = (
            self.s3_enabled
            or self.cloudwatch_enabled
            or self.iot_enabled
            or db_engine == "postgresql"
        )
        boto_ok = self.boto3_available()
        return {
            "aws_enabled": self.aws_enabled or any_service_configured,
            "aws_region": self.region,
            "boto3_installed": boto_ok,
            "database_engine": db_engine,
            "storage_mode": "s3" if (self.s3_enabled and boto_ok) else "local_ephemeral",
            "s3_enabled": self.s3_enabled,
            "s3_bucket": self.s3_bucket or None,
            "cloudwatch_enabled": self.cloudwatch_enabled,
            "cloudwatch_namespace": self.cloudwatch_namespace if self.cloudwatch_enabled else None,
            "iot_enabled": self.iot_enabled,
            "iot_endpoint": self.iot_endpoint or None,
        }


aws_settings = AwsSettings()
