"""Notification service integrating Amazon SNS with local alert-log fallback."""

from __future__ import annotations

import logging
from typing import Any

from config import Config
from models.db import execute, query_all

try:
    import boto3  # type: ignore
except ImportError:
    boto3 = None

logger = logging.getLogger("stylelane.sns")


def publish_stock_alert(
    product_id: int,
    product_name: str,
    stock_quantity: int,
    reorder_level: int,
) -> dict[str, Any]:
    """Emit a low-stock or out-of-stock notification to Amazon SNS and record it locally."""
    if stock_quantity <= 0:
        alert_type = "OUT_OF_STOCK"
        subject = f"[StyleLane Alert] Out of Stock: {product_name}"
        message = f"URGENT: '{product_name}' has reached 0 units in inventory. Trigger vendor replenishment."
    elif stock_quantity <= reorder_level:
        alert_type = "LOW_STOCK"
        subject = f"[StyleLane Alert] Low Stock: {product_name}"
        message = f"Low stock alert: '{product_name}' has {stock_quantity} units left (threshold: {reorder_level})."
    else:
        return {"triggered": False}

    channel = "SNS_LOCAL_SIM"
    sns_message_id = None

    if Config.USE_AWS_SNS and Config.AWS_SNS_TOPIC_ARN and boto3 is not None:
        try:
            sns_client = boto3.client("sns", region_name=Config.AWS_REGION)
            response = sns_client.publish(
                TopicArn=Config.AWS_SNS_TOPIC_ARN,
                Subject=subject[:100],
                Message=message,
            )
            sns_message_id = response.get("MessageId")
            channel = "AWS_SNS"
        except Exception as exc:
            logger.warning("AWS SNS publish failed, falling back to local alert log: %s", exc)

    execute(
        """
        INSERT INTO stock_alerts (product_id, alert_type, message, channel, is_resolved)
        VALUES (?, ?, ?, ?, 0)
        """,
        (product_id, alert_type, message, channel),
    )

    return {
        "triggered": True,
        "alert_type": alert_type,
        "channel": channel,
        "sns_message_id": sns_message_id,
        "message": message,
    }


def resolve_alerts_for_product(product_id: int) -> None:
    """Mark open stock alerts for a product as resolved once restocked above threshold."""
    execute(
        "UPDATE stock_alerts SET is_resolved = 1 WHERE product_id = ? AND is_resolved = 0",
        (product_id,),
    )


def get_recent_alerts(limit: int = 20) -> list[dict[str, Any]]:
    """Fetch recent stock alerts joined with product metadata."""
    return query_all(
        """
        SELECT a.id, a.product_id, p.product_code, p.name AS product_name, p.stock_quantity,
               a.alert_type, a.message, a.channel, a.is_resolved, a.created_at
        FROM stock_alerts a
        JOIN products p ON p.id = a.product_id
        ORDER BY a.is_resolved ASC, a.id DESC
        LIMIT ?
        """,
        (limit,),
    )


def get_sns_status() -> dict[str, Any]:
    """Return SNS configuration status."""
    if Config.USE_AWS_SNS and Config.AWS_SNS_TOPIC_ARN and boto3 is not None:
        return {
            "backend": "Amazon SNS",
            "mode": "cloud",
            "topic_arn": Config.AWS_SNS_TOPIC_ARN,
        }
    return {
        "backend": "Local SNS Simulator (DB + Log)",
        "mode": "local",
        "topic_arn": Config.AWS_SNS_TOPIC_ARN or "local://stylelane-stock-alerts",
    }
