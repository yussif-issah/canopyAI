"""
CanopyAI — Auth Routes
Register, login, token refresh, password reset
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime
from pydantic import BaseModel, EmailStr

from db.session import get_db
from models.models import User, Organization, SubscriptionPlan
from core.security import (
    hash_password, verify_password,
    create_access_token, create_refresh_token, decode_token,
    get_current_user
)
from core.config import settings
from services.email_service import EmailService
from services.billing_service import BillingService

router = APIRouter()


# ─── SCHEMAS ──────────────────────────────
class RegisterRequest(BaseModel):
    full_name:     str
    email:         EmailStr
    password:      str
    org_name:      str
    org_type:      str = "NGO"

class LoginRequest(BaseModel):
    email:    EmailStr
    password: str

class RefreshRequest(BaseModel):
    refresh_token: str

class TokenResponse(BaseModel):
    access_token:  str
    refresh_token: str
    token_type:    str = "bearer"
    user_id:       int
    org_id:        int
    role:          str


# ─── REGISTER ─────────────────────────────
@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    # Check email uniqueness
    result = await db.execute(select(User).where(User.email == data.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    # Create organization
    import re
    slug = re.sub(r"[^a-z0-9-]", "-", data.org_name.lower()).strip("-")
    slug = re.sub(r"-+", "-", slug)

    # Ensure slug uniqueness
    existing = await db.execute(
        select(Organization).where(Organization.slug == slug)
    )
    if existing.scalar_one_or_none():
        slug = f"{slug}-{data.email.split('@')[0]}"

    org = Organization(
        name=data.org_name,
        slug=slug,
        org_type=data.org_type,
        subscription_plan=SubscriptionPlan.STARTER,
        subscription_active=False,
    )
    db.add(org)
    await db.flush()

    # Create Stripe customer
    stripe_customer_id = await BillingService.create_customer(org)
    if stripe_customer_id:
        org.stripe_customer_id = stripe_customer_id

    # Create user
    user = User(
        email=data.email,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        role="org_admin",
        organization_id=org.id,
        is_verified=False,
    )
    db.add(user)
    await db.flush()
    await db.commit()

    # Send welcome email
    html = EmailService.render_welcome_email(user.full_name, org.name)
    await EmailService.send_email(
        to=user.email,
        subject="Welcome to CanopyAI 🌿",
        html=html,
    )

    access_token  = create_access_token({"sub": str(user.id)})
    refresh_token = create_refresh_token({"sub": str(user.id)})

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=user.id,
        org_id=org.id,
        role=user.role.value,
    )


# ─── LOGIN ────────────────────────────────
@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user   = result.scalar_one_or_none()

    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    user.last_login_at = datetime.utcnow()
    await db.commit()

    access_token  = create_access_token({"sub": str(user.id)})
    refresh_token = create_refresh_token({"sub": str(user.id)})

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=user.id,
        org_id=user.organization_id,
        role=user.role.value,
    )


# ─── REFRESH ──────────────────────────────
@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(data: RefreshRequest, db: AsyncSession = Depends(get_db)):
    payload = decode_token(data.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user = await db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found")

    access_token  = create_access_token({"sub": str(user.id)})
    refresh_token = create_refresh_token({"sub": str(user.id)})

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=user.id,
        org_id=user.organization_id,
        role=user.role.value,
    )


# ─── ME ───────────────────────────────────
@router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id":          current_user.id,
        "email":       current_user.email,
        "full_name":   current_user.full_name,
        "role":        current_user.role.value,
        "org_id":      current_user.organization_id,
        "is_verified": current_user.is_verified,
    }
