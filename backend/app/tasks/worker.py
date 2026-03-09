"""
CanopyAI — Celery Worker & Scheduled Tasks
Background jobs for satellite monitoring pipeline
"""
from celery import Celery
from celery.schedules import crontab
from loguru import logger
import asyncio

from core.config import settings

# ─── CELERY APP ───────────────────────────
celery_app = Celery(
    "canopyai",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.worker"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.tasks.worker.run_area_analysis":    {"queue": "analysis"},
        "app.tasks.worker.generate_report_task": {"queue": "reports"},
        "app.tasks.worker.send_weekly_reports":  {"queue": "reports"},
    },
)

# ─── BEAT SCHEDULE ────────────────────────
celery_app.conf.beat_schedule = {
    # Check for new imagery every 12 hours
    "scan-all-areas-for-new-imagery": {
        "task":     "app.tasks.worker.scan_all_active_areas",
        "schedule": crontab(hour="*/12", minute="0"),
    },
    # Generate monthly reports on 1st of each month
    "generate-monthly-reports": {
        "task":     "app.tasks.worker.trigger_monthly_reports",
        "schedule": crontab(day_of_month="1", hour="6", minute="0"),
    },
    # Generate weekly reports every Monday
    "generate-weekly-reports": {
        "task":     "app.tasks.worker.trigger_weekly_reports",
        "schedule": crontab(day_of_week="monday", hour="7", minute="0"),
    },
    # Health check every hour
    "system-health-check": {
        "task":     "app.tasks.worker.health_check",
        "schedule": crontab(minute="0"),
    },
}


# ─── HELPER: run async in sync celery task ─
def run_async(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ─── TASKS ────────────────────────────────

@celery_app.task(
    name="app.tasks.worker.run_area_analysis",
    bind=True,
    max_retries=3,
    default_retry_delay=300,
    autoretry_for=(Exception,),
)
def run_area_analysis(self, area_id: int, target_date_str: str = None):
    """
    Run full analysis pipeline for a single area of interest.
    Called on schedule or manually triggered.
    """
    from app.db.session import AsyncSessionLocal
    from app.services.analysis_service import AnalysisService
    from datetime import datetime

    logger.info(f"[Task] Starting analysis for area_id={area_id}")

    target_date = None
    if target_date_str:
        target_date = datetime.fromisoformat(target_date_str)

    async def _run():
        async with AsyncSessionLocal() as db:
            result = await AnalysisService.run_analysis_for_area(
                db=db,
                area_id=area_id,
                target_date=target_date,
            )
            return result.id if result else None

    analysis_id = run_async(_run())
    logger.info(f"[Task] Analysis complete: area_id={area_id}, analysis_id={analysis_id}")
    return {"area_id": area_id, "analysis_id": analysis_id}


@celery_app.task(name="app.tasks.worker.scan_all_active_areas")
def scan_all_active_areas():
    """
    Scheduled task: find all active areas due for analysis and queue them.
    Runs every 12 hours.
    """
    from app.db.session import AsyncSessionLocal
    from app.models.models import AreaOfInterest
    from sqlalchemy import select, and_
    from datetime import datetime, timedelta

    logger.info("[Task] Scanning all active areas for analysis...")

    async def _find_areas():
        async with AsyncSessionLocal() as db:
            # Find areas where last_analysis is older than their frequency setting
            # or never analyzed
            result = await db.execute(
                select(AreaOfInterest).where(
                    and_(
                        AreaOfInterest.monitoring_active == True,
                    )
                )
            )
            areas = result.scalars().all()
            due_areas = []
            now = datetime.utcnow()
            for area in areas:
                freq_days = area.analysis_frequency_days or 5
                if not area.last_analysis_at:
                    due_areas.append(area.id)
                elif (now - area.last_analysis_at).days >= freq_days:
                    due_areas.append(area.id)
            return due_areas

    area_ids = run_async(_find_areas())
    logger.info(f"[Task] Found {len(area_ids)} areas due for analysis")

    for area_id in area_ids:
        run_area_analysis.apply_async(
            args=[area_id],
            queue="analysis",
            countdown=5,  # small delay to avoid overload
        )

    return {"queued": len(area_ids), "area_ids": area_ids}


@celery_app.task(
    name="app.tasks.worker.generate_report_task",
    bind=True,
    max_retries=2,
)
def generate_report_task(self, report_id: int):
    """Generate a PDF report for a given report record."""
    from app.db.session import AsyncSessionLocal
    from app.services.report_service import ReportService
    from app.services.email_service import EmailService
    from app.models.models import Report, Organization
    from sqlalchemy import select

    logger.info(f"[Task] Generating report {report_id}")

    async def _generate():
        async with AsyncSessionLocal() as db:
            report = await ReportService.generate_report(db, report_id)
            if report and report.pdf_url:
                # Get org for email
                org = await db.get(Organization, report.organization_id)
                if org:
                    # Notify org admins
                    from app.models.models import User, UserRole
                    user_result = await db.execute(
                        select(User).where(
                            User.organization_id == org.id,
                            User.role == UserRole.ORG_ADMIN,
                            User.notify_email == True,
                        )
                    )
                    admins = user_result.scalars().all()
                    period = f"{report.period_start.strftime('%B %Y')}"
                    html = EmailService.render_report_ready_email(
                        org_name=org.name,
                        report_title=report.title,
                        report_type=report.report_type.value,
                        period=period,
                        pdf_url=report.pdf_url,
                    )
                    for admin in admins:
                        await EmailService.send_email(
                            to=admin.email,
                            subject=f"Your {report.report_type.value} report is ready — CanopyAI",
                            html=html,
                        )
            return report.id if report else None

    report_id = run_async(_generate())
    logger.info(f"[Task] Report generation complete: {report_id}")
    return {"report_id": report_id}


@celery_app.task(name="app.tasks.worker.trigger_monthly_reports")
def trigger_monthly_reports():
    """Trigger monthly reports for all active professional+ organizations."""
    from app.db.session import AsyncSessionLocal
    from app.models.models import Organization, Report, ReportType, ReportStatus, SubscriptionPlan
    from sqlalchemy import select
    from datetime import datetime
    from dateutil.relativedelta import relativedelta

    async def _trigger():
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Organization).where(
                    Organization.subscription_active == True,
                    Organization.subscription_plan.in_([
                        SubscriptionPlan.PROFESSIONAL,
                        SubscriptionPlan.ENTERPRISE,
                    ])
                )
            )
            orgs = result.scalars().all()
            now  = datetime.utcnow()
            period_end   = now.replace(day=1) - relativedelta(days=1)
            period_start = period_end.replace(day=1)

            created = []
            for org in orgs:
                report = Report(
                    organization_id=org.id,
                    title=f"Monthly Monitoring Report — {period_start.strftime('%B %Y')}",
                    report_type=ReportType.MONTHLY,
                    status=ReportStatus.GENERATING,
                    period_start=period_start,
                    period_end=period_end,
                )
                db.add(report)
                await db.flush()
                created.append(report.id)

            await db.commit()
            return created

    report_ids = run_async(_trigger())
    logger.info(f"[Task] Triggered {len(report_ids)} monthly reports")
    for rid in report_ids:
        generate_report_task.apply_async(args=[rid], queue="reports")
    return {"triggered": len(report_ids)}


@celery_app.task(name="app.tasks.worker.trigger_weekly_reports")
def trigger_weekly_reports():
    """Trigger weekly reports for enterprise organizations."""
    from app.db.session import AsyncSessionLocal
    from app.models.models import Organization, Report, ReportType, ReportStatus, SubscriptionPlan
    from sqlalchemy import select
    from datetime import datetime, timedelta

    async def _trigger():
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Organization).where(
                    Organization.subscription_active == True,
                    Organization.subscription_plan == SubscriptionPlan.ENTERPRISE,
                )
            )
            orgs = result.scalars().all()
            now  = datetime.utcnow()
            period_end   = now - timedelta(days=1)
            period_start = now - timedelta(days=7)
            created = []
            for org in orgs:
                report = Report(
                    organization_id=org.id,
                    title=f"Weekly Monitoring Report — {period_start.strftime('%b %d')} to {period_end.strftime('%b %d, %Y')}",
                    report_type=ReportType.MONTHLY,
                    status=ReportStatus.GENERATING,
                    period_start=period_start,
                    period_end=period_end,
                )
                db.add(report)
                await db.flush()
                created.append(report.id)
            await db.commit()
            return created

    report_ids = run_async(_trigger())
    for rid in report_ids:
        generate_report_task.apply_async(args=[rid], queue="reports")
    return {"triggered": len(report_ids)}


@celery_app.task(name="app.tasks.worker.health_check")
def health_check():
    """Basic system health check."""
    logger.debug("[Task] Health check OK")
    return {"status": "ok"}


# Export
worker = celery_app
