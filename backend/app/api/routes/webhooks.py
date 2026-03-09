"""CanopyAI — Webhooks Route (Stripe)"""
from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from db.session import get_db
from services.billing_service import BillingService

router = APIRouter()


@router.post("/stripe")
async def stripe_webhook(
    request: Request,
    db:      AsyncSession = Depends(get_db),
):
    payload    = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    try:
        await BillingService.handle_webhook(db, payload, sig_header)
        return {"status": "ok"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
