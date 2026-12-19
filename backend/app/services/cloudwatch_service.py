"""Optional Amazon CloudWatch custom metrics and structured logging service.

When CLOUDWATCH_ENABLED=true, emits operational metrics (detections, hazards,
inference latency, fog score) to the configured CloudWatch namespace. All failures
are caught and logged locally so observability never blocks API traffic.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from app.services.aws_config import aws_settings

logger = logging.getLogger("fogguard.aws.cloudwatch")


class CloudWatchService:
    """Publishes custom FogGuard AI metrics to Amazon CloudWatch."""

    def __init__(self) -> None:
        self._client: Any = None

    @property
    def enabled(self) -> bool:
        return aws_settings.cloudwatch_enabled

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        import boto3

        self._client = boto3.client("cloudwatch", region_name=aws_settings.region)
        return self._client

    def emit_event_log(self, event_name: str, payload: dict[str, Any]) -> None:
        """Write a single-line structured JSON log suitable for CloudWatch Logs Insights."""
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": "fogguard-backend",
            "event": event_name,
            **payload,
        }
        logger.info(json.dumps(record, default=str))

    def put_metrics(self, metrics: list[dict[str, Any]]) -> bool:
        """Send a batch of CloudWatch MetricDatum records."""
        if not self.enabled or not metrics:
            return False
        now = datetime.now(timezone.utc)
        datum_list = [
            {
                "MetricName": m["name"],
                "Timestamp": now,
                "Value": float(m["value"]),
                "Unit": m.get("unit", "Count"),
                "Dimensions": [
                    {"Name": k, "Value": str(v)} for k, v in (m.get("dimensions") or {}).items()
                ],
            }
            for m in metrics
        ]
        try:
            client = self._get_client()
            client.put_metric_data(
                Namespace=aws_settings.cloudwatch_namespace,
                MetricData=datum_list,
            )
            return True
        except Exception as exc:
            logger.warning("CloudWatch put_metric_data failed: %s", exc)
            return False

    def record_detection_metrics(
        self,
        *,
        mode: str,
        inference_ms: float,
        detections_count: int,
        fog_score: int,
        hazards_created: int,
    ) -> bool:
        """Record YOLOv8 + OpenCV fog analysis metrics."""
        dims = {"Mode": mode}
        return self.put_metrics(
            [
                {"name": "InferenceLatencyMs", "value": inference_ms, "unit": "Milliseconds", "dimensions": dims},
                {"name": "ObjectsDetected", "value": detections_count, "unit": "Count", "dimensions": dims},
                {"name": "FogSeverityScore", "value": fog_score, "unit": "None", "dimensions": dims},
                {"name": "HazardsCreated", "value": hazards_created, "unit": "Count", "dimensions": dims},
            ]
        )

    def record_hazard_event(self, *, event_type: str, trust_score: int, risk_level: int) -> bool:
        """Record a Hazard Trust Network lifecycle event."""
        dims = {"EventType": event_type}
        return self.put_metrics(
            [
                {"name": "HazardLifecycleEvents", "value": 1, "unit": "Count", "dimensions": dims},
                {"name": "HazardTrustScore", "value": trust_score, "unit": "None", "dimensions": dims},
                {"name": "HazardRiskLevel", "value": risk_level, "unit": "None", "dimensions": dims},
            ]
        )


cloudwatch_service = CloudWatchService()
