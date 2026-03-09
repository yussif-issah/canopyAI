"""
CanopyAI — Billing Service
Stripe subscription management
"""
import stripe
from typing import Optional, Dict
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings, PLAN_LIMITS
from models.models import Organization, SubscriptionPlan

stripe.api_key = settings.STRIPE_SECRET_KEY


class BillingService:

    @staticmethod
    async def create_customer(org: Organization) -> Optional[str]:
        """Create a Stripe customer for an organization."""
        try:
            customer = stripe.Customer.create(
                name=org.name,
                metadata={"org_id": str(org.id), "org_slug": org.slug},
            )
            return customer.id
        except stripe.StripeError as e:
            logger.error(f"Stripe customer creation failed: {e}")
            return None

    @staticmethod
    async def create_subscription(
        org: Organization,
        plan: str,
        payment_method_id: Optional[str] = None,
    ) -> Dict:
        """Create a Stripe subscription."""
        try:
            if not org.stripe_customer_id:
                raise ValueError("Organization has no Stripe customer")

            price_id = PLAN_LIMITS[plan]["price_id"]
            if not price_id:
                raise ValueError(f"No price ID configured for plan: {plan}")

            kwargs = {
                "customer":        org.stripe_customer_id,
                "items":           [{"price": price_id}],
                "payment_behavior":"default_incomplete",
                "expand":          ["latest_invoice.payment_intent"],
                "metadata":        {"org_id": str(org.id), "plan": plan},
            }

            if payment_method_id:
                kwargs["default_payment_method"] = payment_method_id

            sub = stripe.Subscription.create(**kwargs)

            return {
                "subscription_id":    sub.id,
                "status":             sub.status,
                "client_secret":      sub.latest_invoice.payment_intent.client_secret
                    if sub.latest_invoice and sub.latest_invoice.payment_intent else None,
                "current_period_end": sub.current_period_end,
            }
        except stripe.StripeError as e:
            logger.error(f"Subscription creation failed: {e}")
            raise

    @staticmethod
    async def cancel_subscription(subscription_id: str, at_period_end: bool = True) -> bool:
        """Cancel a Stripe subscription."""
        try:
            if at_period_end:
                stripe.Subscription.modify(
                    subscription_id,
                    cancel_at_period_end=True
                )
            else:
                stripe.Subscription.cancel(subscription_id)
            return True
        except stripe.StripeError as e:
            logger.error(f"Subscription cancellation failed: {e}")
            return False

    @staticmethod
    async def change_plan(
        subscription_id: str,
        new_plan: str,
    ) -> bool:
        """Upgrade or downgrade subscription plan."""
        try:
            price_id = PLAN_LIMITS[new_plan]["price_id"]
            sub      = stripe.Subscription.retrieve(subscription_id)

            stripe.Subscription.modify(
                subscription_id,
                items=[{
                    "id":    sub["items"]["data"][0].id,
                    "price": price_id,
                }],
                proration_behavior="create_prorations",
                metadata={"plan": new_plan},
            )
            return True
        except stripe.StripeError as e:
            logger.error(f"Plan change failed: {e}")
            return False

    @staticmethod
    async def get_billing_portal_url(
        customer_id: str,
        return_url: str = "https://app.canopyai.io/settings/billing"
    ) -> Optional[str]:
        """Generate a Stripe customer portal session URL."""
        try:
            session = stripe.billing_portal.Session.create(
                customer=customer_id,
                return_url=return_url,
            )
            return session.url
        except stripe.StripeError as e:
            logger.error(f"Billing portal session failed: {e}")
            return None

    @staticmethod
    async def handle_webhook(
        db: AsyncSession,
        payload: bytes,
        sig_header: str,
    ):
        """Process Stripe webhook events."""
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )
        except stripe.SignatureVerificationError:
            raise ValueError("Invalid webhook signature")

        event_type = event["type"]
        data       = event["data"]["object"]

        if event_type == "customer.subscription.updated":
            await BillingService._handle_subscription_updated(db, data)
        elif event_type == "customer.subscription.deleted":
            await BillingService._handle_subscription_deleted(db, data)
        elif event_type == "invoice.payment_failed":
            await BillingService._handle_payment_failed(db, data)
        elif event_type == "invoice.payment_succeeded":
            await BillingService._handle_payment_succeeded(db, data)

        logger.info(f"Stripe webhook processed: {event_type}")

    @staticmethod
    async def _handle_subscription_updated(db: AsyncSession, data: dict):
        from sqlalchemy import select
        org_id = int(data.get("metadata", {}).get("org_id", 0))
        if not org_id:
            return
        result = await db.execute(
            select(Organization).where(Organization.id == org_id)
        )
        org = result.scalar_one_or_none()
        if not org:
            return
        plan = data.get("metadata", {}).get("plan", "starter")
        org.subscription_plan      = SubscriptionPlan(plan)
        org.subscription_active    = data["status"] == "active"
        org.stripe_subscription_id = data["id"]
        await db.commit()
        logger.info(f"Org {org_id} subscription updated: {plan} / {data['status']}")

    @staticmethod
    async def _handle_subscription_deleted(db: AsyncSession, data: dict):
        from sqlalchemy import select
        org_id = int(data.get("metadata", {}).get("org_id", 0))
        if not org_id:
            return
        result = await db.execute(
            select(Organization).where(Organization.id == org_id)
        )
        org = result.scalar_one_or_none()
        if org:
            org.subscription_active = False
            await db.commit()

    @staticmethod
    async def _handle_payment_failed(db: AsyncSession, data: dict):
        customer_id = data.get("customer")
        logger.warning(f"Payment failed for customer: {customer_id}")
        # TODO: send payment failure email

    @staticmethod
    async def _handle_payment_succeeded(db: AsyncSession, data: dict):
        logger.info(f"Payment succeeded for invoice: {data.get('id')}")
