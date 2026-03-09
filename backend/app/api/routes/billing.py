"""CanopyAI — Billing Routes"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Optional
from db.session import get_db
from models.models import User, Organization, SubscriptionPlan
from core.security import get_current_user, require_admin
from services.billing_service import BillingService

router = APIRouter()


class SubscribeRequest(BaseModel):
    plan:               str
    payment_method_id:  Optional[str] = None


class ChangePlanRequest(BaseModel):
    new_plan: str


@router.get("/status")
async def billing_status(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    org = await db.get(Organization, current_user.organization_id)
    return {
        "subscription_plan":    org.subscription_plan.value,
        "subscription_active":  org.subscription_active,
        "stripe_customer_id":   bool(org.stripe_customer_id),
        "trial_ends_at":        org.trial_ends_at.isoformat() if org.trial_ends_at else None,
    }


@router.post("/subscribe")
async def subscribe(
    data:         SubscribeRequest,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(require_admin),
):
    if data.plan not in ("starter", "professional", "enterprise"):
        raise HTTPException(status_code=400, detail="Invalid plan")

    org = await db.get(Organization, current_user.organization_id)
    if not org.stripe_customer_id:
        customer_id = await BillingService.create_customer(org)
        if customer_id:
            org.stripe_customer_id = customer_id
            await db.commit()

    result = await BillingService.create_subscription(
        org=org,
        plan=data.plan,
        payment_method_id=data.payment_method_id,
    )
    return result


@router.post("/change-plan")
async def change_plan(
    data:         ChangePlanRequest,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(require_admin),
):
    org = await db.get(Organization, current_user.organization_id)
    if not org.stripe_subscription_id:
        raise HTTPException(status_code=400, detail="No active subscription")

    success = await BillingService.change_plan(org.stripe_subscription_id, data.new_plan)
    if not success:
        raise HTTPException(status_code=500, detail="Plan change failed")

    org.subscription_plan = SubscriptionPlan(data.new_plan)
    await db.commit()
    return {"plan": data.new_plan, "status": "updated"}


@router.post("/cancel")
async def cancel_subscription(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(require_admin),
):
    org = await db.get(Organization, current_user.organization_id)
    if not org.stripe_subscription_id:
        raise HTTPException(status_code=400, detail="No active subscription")

    success = await BillingService.cancel_subscription(org.stripe_subscription_id)
    return {"status": "cancelled" if success else "failed"}


@router.get("/portal")
async def billing_portal(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(require_admin),
):
    org = await db.get(Organization, current_user.organization_id)
    if not org.stripe_customer_id:
        raise HTTPException(status_code=400, detail="No Stripe customer")

    url = await BillingService.get_billing_portal_url(org.stripe_customer_id)
    if not url:
        raise HTTPException(status_code=500, detail="Could not create portal session")
    return {"url": url}
