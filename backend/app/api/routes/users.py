"""CanopyAI — Users Routes"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from pydantic import BaseModel, EmailStr
from db.session import get_db
from models.models import User
from core.security import get_current_user, hash_password

router = APIRouter()


class UserUpdate(BaseModel):
    full_name:    Optional[str] = None
    phone:        Optional[str] = None
    timezone:     Optional[str] = None
    notify_email: Optional[bool] = None
    notify_sms:   Optional[bool] = None


class PasswordChange(BaseModel):
    current_password: str
    new_password:     str


@router.get("")
async def list_org_users(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    result = await db.execute(
        select(User).where(User.organization_id == current_user.organization_id)
    )
    users = result.scalars().all()
    return [_user_dict(u) for u in users]


@router.patch("/me")
async def update_me(
    data:         UserUpdate,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(current_user, field, value)
    await db.commit()
    return _user_dict(current_user)


@router.post("/me/change-password")
async def change_password(
    data:         PasswordChange,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    from app.core.security import verify_password
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    current_user.hashed_password = hash_password(data.new_password)
    await db.commit()
    return {"message": "Password updated successfully"}


def _user_dict(u: User) -> dict:
    return {
        "id":          u.id,
        "email":       u.email,
        "full_name":   u.full_name,
        "role":        u.role.value,
        "phone":       u.phone,
        "timezone":    u.timezone,
        "notify_email": u.notify_email,
        "notify_sms":  u.notify_sms,
        "is_active":   u.is_active,
        "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
    }
