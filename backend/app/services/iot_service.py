"""Optional AWS IoT Core MQTT publisher for connected vehicle hazard alerts.

When AWS_IOT_ENABLED=true and AWS_IOT_ENDPOINT is set, publishes JSON hazard
and detection events to AWS IoT Core topics using boto3's iot-data client.
Fails gracefully when disabled or unreachable so local REST/WebSocket flows are
never interrupted.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from app.services.aws_config import aws_settings

logger = logging.getLogger("fogguard.aws.iot")


class IotCoreService:
    """Publishes real-time hazard notifications to AWS IoT Core MQTT topics."""

    def __init__(self) -> None:
        self._client: Any = None

    @property
    def enabled(self) -> bool:
        return aws_settings.iot_enabled

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        import boto3

        endpoint = aws_settings.iot_endpoint
        if not endpoint.startswith(("https://", "http://")):
            endpoint = f"https://{endpoint}"
        self._client = boto3.client(
            "iot-data",
            region_name=aws_settings.region,
            endpoint_url=endpoint,
        )
        return self._client

    def publish_event(self, subtopic: str, event_type: str, data: dict[str, Any]) -> bool:
        """Publish a structured JSON payload to `<prefix>/<subtopic>`."""
        if not self.enabled:
            return False
        topic = f"{aws_settings.iot_topic_prefix}/{subtopic.lstrip('/')}"
        envelope = {
            "event": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": data,
        }
        try:
            client = self._get_client()
            client.publish(
                topic=topic,
                qos=1,
                payload=json.dumps(envelope, default=str).encode("utf-8"),
            )
            return True
        except Exception as exc:
            logger.warning("AWS IoT Core publish to %s failed: %s", topic, exc)
            return False


iot_service = IotCoreService()
