"""
CanopyAI — Alert & Notification Service
Handles multi-channel alert delivery: email, SMS, Slack, webhook
"""
import json
import hmac
import hashlib
import httpx
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from loguru import logger

import resend
from twilio.rest import Client as TwilioClient

from models.models import Alert, Organization, NotificationConfig, NotificationChannel
from core.config import settings
from services.email_service import EmailService


class AlertService:

    @staticmethod
    async def send_notifications(
        db: AsyncSession,
        alert: Alert,
        org: Optional[Organization],
    ):
        """
        Dispatch alert notifications across all configured channels.
        Respects severity filters per channel.
        """
        if not org:
            return

        # Load notification configs for this org
        result = await db.execute(
            select(NotificationConfig)
            .where(
                NotificationConfig.organization_id == org.id,
                NotificationConfig.is_active == True
            )
        )
        configs = result.scalars().all()

        channels_notified = []

        for config in configs:
            # Check if this channel handles this severity
            if alert.severity.value not in (config.alert_severities or []):
                continue

            try:
                if config.channel == NotificationChannel.EMAIL:
                    await AlertService._send_email_alert(alert, org, config)
                    channels_notified.append("email")

                elif config.channel == NotificationChannel.SMS:
                    await AlertService._send_sms_alert(alert, org, config)
                    channels_notified.append("sms")

                elif config.channel == NotificationChannel.SLACK:
                    await AlertService._send_slack_alert(alert, org, config)
                    channels_notified.append("slack")

                elif config.channel == NotificationChannel.WEBHOOK:
                    await AlertService._send_webhook_alert(alert, org, config)
                    channels_notified.append("webhook")

            except Exception as e:
                logger.error(f"Failed to send {config.channel} notification: {e}")

        # Update alert with channels notified
        alert.notifications_sent = channels_notified
        logger.info(f"Alert {alert.id} sent via: {channels_notified}")

    # ─── EMAIL ─────────────────────────────
    @staticmethod
    async def _send_email_alert(
        alert: Alert,
        org: Organization,
        config: NotificationConfig,
    ):
        """Send alert via email using Resend."""
        if not settings.RESEND_API_KEY:
            logger.warning("Resend API key not configured")
            return

        recipients = config.email_addresses or []
        if not recipients:
            return

        severity_emoji = {
            "critical": "🚨",
            "warning": "⚠️",
            "information": "ℹ️",
        }.get(alert.severity.value, "📊")

        subject = f"{severity_emoji} [{alert.severity.value.upper()}] {alert.title}"

        html_body = EmailService.render_alert_email(
            alert=alert,
            organization=org,
        )

        resend.api_key = settings.RESEND_API_KEY
        for email in recipients:
            try:
                resend.Emails.send({
                    "from":    f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>",
                    "to":      email,
                    "subject": subject,
                    "html":    html_body,
                })
                logger.info(f"Alert email sent to {email}")
            except Exception as e:
                logger.error(f"Failed to send alert email to {email}: {e}")

    # ─── SMS ───────────────────────────────
    @staticmethod
    async def _send_sms_alert(
        alert: Alert,
        org: Organization,
        config: NotificationConfig,
    ):
        """Send alert via SMS using Twilio."""
        if not settings.TWILIO_ACCOUNT_SID:
            return

        phones = config.phone_numbers or []
        if not phones:
            return

        message = (
            f"[CanopyAI {alert.severity.value.upper()}] "
            f"{alert.title}. "
            f"{alert.change_ha:.1f}ha affected. "
            f"Login to CanopyAI dashboard for details."
        )

        client = TwilioClient(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        for phone in phones:
            try:
                client.messages.create(
                    body=message,
                    from_=settings.TWILIO_FROM_NUMBER,
                    to=phone
                )
                logger.info(f"Alert SMS sent to {phone}")
            except Exception as e:
                logger.error(f"SMS failed to {phone}: {e}")

    # ─── SLACK ─────────────────────────────
    @staticmethod
    async def _send_slack_alert(
        alert: Alert,
        org: Organization,
        config: NotificationConfig,
    ):
        """Send rich Slack block kit message."""
        if not config.slack_webhook_url:
            return

        color = {
            "critical":    "#ef4444",
            "warning":     "#f97316",
            "information": "#3b82f6",
        }.get(alert.severity.value, "#6b7280")

        severity_emoji = {
            "critical": "🚨",
            "warning": "⚠️",
            "information": "ℹ️",
        }.get(alert.severity.value, "📊")

        payload = {
            "attachments": [{
                "color": color,
                "blocks": [
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": f"{severity_emoji} {alert.title}"
                        }
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": alert.description
                        }
                    },
                    {
                        "type": "section",
                        "fields": [
                            {"type": "mrkdwn", "text": f"*Severity:*\n{alert.severity.value.upper()}"},
                            {"type": "mrkdwn", "text": f"*Area Affected:*\n{alert.change_ha:.1f} ha"},
                            {"type": "mrkdwn", "text": f"*Change Type:*\n{alert.change_type or 'N/A'}"},
                            {"type": "mrkdwn", "text": f"*Detected:*\n{alert.created_at.strftime('%Y-%m-%d %H:%M UTC')}"},
                        ]
                    },
                    {
                        "type": "actions",
                        "elements": [{
                            "type": "button",
                            "text": {"type": "plain_text", "text": "View in Dashboard →"},
                            "url":  f"https://app.canopyai.io/alerts/{alert.id}",
                            "style": "primary",
                        }]
                    }
                ]
            }]
        }

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                config.slack_webhook_url,
                json=payload,
                timeout=10,
            )
            if resp.status_code == 200:
                logger.info(f"Slack alert sent for alert {alert.id}")
            else:
                logger.error(f"Slack webhook failed: {resp.status_code}")

    # ─── WEBHOOK ───────────────────────────
    @staticmethod
    async def _send_webhook_alert(
        alert: Alert,
        org: Organization,
        config: NotificationConfig,
    ):
        """Send signed webhook payload to customer endpoint."""
        if not config.webhook_url:
            return

        payload = {
            "event":       "alert.created",
            "alert_id":    alert.id,
            "severity":    alert.severity.value,
            "title":       alert.title,
            "description": alert.description,
            "area_id":     alert.area_id,
            "change_ha":   alert.change_ha,
            "change_type": alert.change_type,
            "created_at":  alert.created_at.isoformat(),
            "organization_id": alert.organization_id,
        }

        payload_bytes = json.dumps(payload).encode()

        # Sign the payload with HMAC-SHA256
        signature = ""
        if config.webhook_secret:
            signature = hmac.new(
                config.webhook_secret.encode(),
                payload_bytes,
                hashlib.sha256,
            ).hexdigest()

        headers = {
            "Content-Type":        "application/json",
            "X-CanopyAI-Signature": f"sha256={signature}",
            "X-CanopyAI-Event":    "alert.created",
        }

        async with httpx.AsyncClient() as client:
            try:
                resp = await client.post(
                    config.webhook_url,
                    content=payload_bytes,
                    headers=headers,
                    timeout=15,
                )
                logger.info(f"Webhook delivered to {config.webhook_url}: {resp.status_code}")
            except Exception as e:
                logger.error(f"Webhook delivery failed: {e}")

    # ─── ACKNOWLEDGE ───────────────────────
    @staticmethod
    async def acknowledge_alert(
        db: AsyncSession,
        alert_id: int,
        user_id: int,
        notes: Optional[str] = None,
    ) -> Optional[Alert]:
        alert = await db.get(Alert, alert_id)
        if not alert:
            return None

        from app.models.models import AlertStatus
        alert.status             = AlertStatus.ACKNOWLEDGED
        alert.acknowledged_by_id = user_id
        alert.acknowledged_at    = datetime.utcnow()
        if notes:
            alert.resolution_notes = notes

        await db.commit()
        return alert

    @staticmethod
    async def resolve_alert(
        db: AsyncSession,
        alert_id: int,
        user_id: int,
        notes: Optional[str] = None,
    ) -> Optional[Alert]:
        alert = await db.get(Alert, alert_id)
        if not alert:
            return None

        from app.models.models import AlertStatus
        alert.status       = AlertStatus.RESOLVED
        alert.resolved_at  = datetime.utcnow()
        if notes:
            alert.resolution_notes = notes

        await db.commit()
        return alert
