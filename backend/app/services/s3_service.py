"""Optional Amazon S3 storage service for road videos, annotated frames, and detection JSON.

Uses lazy boto3 imports so local development without AWS SDK/credentials continues
to work seamlessly. Upload failures are logged and never crash API endpoints.
"""

from __future__ import annotations

import base64
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.services.aws_config import aws_settings

logger = logging.getLogger("fogguard.aws.s3")


class S3StorageService:
    """Uploads FogGuard AI media artifacts and detection results to Amazon S3."""

    def __init__(self) -> None:
        self._client: Any = None

    @property
    def enabled(self) -> bool:
        return aws_settings.s3_enabled

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        import boto3

        self._client = boto3.client("s3", region_name=aws_settings.region)
        return self._client

    def _build_key(self, category: str, session_id: str, filename: str) -> str:
        date_prefix = datetime.now(timezone.utc).strftime("%Y/%m/%d")
        safe_name = Path(filename).name.replace(" ", "_")
        return f"{aws_settings.s3_prefix}/{category}/{date_prefix}/{session_id}/{safe_name}"

    def _presign_get(self, key: str) -> str | None:
        try:
            client = self._get_client()
            return client.generate_presigned_url(
                "get_object",
                Params={"Bucket": aws_settings.s3_bucket, "Key": key},
                ExpiresIn=aws_settings.s3_presign_ttl_seconds,
            )
        except Exception as exc:
            logger.warning("Failed to presign S3 object %s: %s", key, exc)
            return None

    def upload_file(
        self,
        local_path: str,
        *,
        category: str,
        session_id: str,
        filename: str,
        content_type: str = "application/octet-stream",
    ) -> dict[str, Any] | None:
        """Upload a local file (e.g. uploaded road video) to S3."""
        if not self.enabled:
            return None
        key = self._build_key(category, session_id, filename)
        try:
            client = self._get_client()
            client.upload_file(
                local_path,
                aws_settings.s3_bucket,
                key,
                ExtraArgs={"ContentType": content_type},
            )
            return {
                "bucket": aws_settings.s3_bucket,
                "key": key,
                "uri": f"s3://{aws_settings.s3_bucket}/{key}",
                "presigned_url": self._presign_get(key),
            }
        except Exception as exc:
            logger.warning("S3 upload_file failed for %s: %s", key, exc)
            return None

    def upload_bytes(
        self,
        payload: bytes,
        *,
        category: str,
        session_id: str,
        filename: str,
        content_type: str = "application/octet-stream",
    ) -> dict[str, Any] | None:
        """Upload raw bytes (e.g. image frame) to S3."""
        if not self.enabled:
            return None
        key = self._build_key(category, session_id, filename)
        try:
            client = self._get_client()
            client.put_object(
                Bucket=aws_settings.s3_bucket,
                Key=key,
                Body=payload,
                ContentType=content_type,
            )
            return {
                "bucket": aws_settings.s3_bucket,
                "key": key,
                "uri": f"s3://{aws_settings.s3_bucket}/{key}",
                "presigned_url": self._presign_get(key),
            }
        except Exception as exc:
            logger.warning("S3 upload_bytes failed for %s: %s", key, exc)
            return None

    def upload_data_url_jpeg(
        self,
        data_url: str,
        *,
        session_id: str,
        filename: str,
    ) -> dict[str, Any] | None:
        """Decode a data:image/jpeg;base64,... string and upload it to S3."""
        if not self.enabled or not data_url:
            return None
        try:
            _, encoded = data_url.split(",", 1) if "," in data_url else ("", data_url)
            raw = base64.b64decode(encoded)
        except Exception as exc:
            logger.warning("Failed to decode base64 JPEG for S3 upload: %s", exc)
            return None
        return self.upload_bytes(
            raw,
            category="annotated-frames",
            session_id=session_id,
            filename=filename,
            content_type="image/jpeg",
        )

    def upload_json(
        self,
        data: dict[str, Any],
        *,
        category: str = "detections",
        session_id: str,
        filename: str = "summary.json",
    ) -> dict[str, Any] | None:
        """Serialize a detection summary dictionary and store it in S3."""
        if not self.enabled:
            return None
        body = json.dumps(data, indent=2, default=str).encode("utf-8")
        return self.upload_bytes(
            body,
            category=category,
            session_id=session_id,
            filename=filename,
            content_type="application/json",
        )


s3_service = S3StorageService()
