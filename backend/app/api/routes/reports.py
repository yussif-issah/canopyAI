"""CanopyAI — Reports Routes"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional
from datetime import datetime
from pydantic import BaseModel
from db.session import get_db
from models.models import Report, User, ReportType, ReportStatus
from core.security import get_current_user
from tasks.worker import generate_report_task

router = APIRouter()


class ReportCreate(BaseModel):
    title:        str
    report_type:  str = "monthly"
    period_start: datetime
    period_end:   datetime
    area_ids:     Optional[list] = None


@router.get("")
async def list_reports(
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    result = await db.execute(
        select(Report)
        .where(Report.organization_id == current_user.organization_id)
        .order_by(Report.created_at.desc())
        .limit(50)
    )
    reports = result.scalars().all()
    return [_report_dict(r) for r in reports]


@router.post("", status_code=201)
async def create_report(
    data:         ReportCreate,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    report = Report(
        organization_id=current_user.organization_id,
        title=data.title,
        report_type=ReportType(data.report_type),
        status=ReportStatus.GENERATING,
        period_start=data.period_start,
        period_end=data.period_end,
        area_ids=data.area_ids,
        generated_by_id=current_user.id,
    )
    db.add(report)
    await db.flush()
    await db.commit()

    # Queue generation
    generate_report_task.apply_async(args=[report.id], queue="reports")
    return _report_dict(report)


@router.get("/{report_id}")
async def get_report(
    report_id:    int,
    db:           AsyncSession = Depends(get_db),
    current_user: User         = Depends(get_current_user),
):
    report = await db.get(Report, report_id)
    if not report or report.organization_id != current_user.organization_id:
        raise HTTPException(status_code=404, detail="Report not found")
    return _report_dict(report)


def _report_dict(r: Report) -> dict:
    return {
        "id":           r.id,
        "title":        r.title,
        "report_type":  r.report_type.value,
        "status":       r.status.value,
        "period_start": r.period_start.isoformat(),
        "period_end":   r.period_end.isoformat(),
        "pdf_url":      r.pdf_url,
        "file_size_bytes": r.file_size_bytes,
        "summary":      r.summary,
        "created_at":   r.created_at.isoformat() if r.created_at else None,
    }
