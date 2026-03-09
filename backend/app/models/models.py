"""
CanopyAI — Database Models
All ORM models for the system
"""
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime,
    ForeignKey, Text, Enum, JSON, BigInteger
)
from sqlalchemy.orm import relationship, DeclarativeBase
from sqlalchemy.sql import func
from geoalchemy2 import Geometry
import enum


class Base(DeclarativeBase):
    pass


# ─── ENUMS ────────────────────────────────
class UserRole(str, enum.Enum):
    SUPER_ADMIN = "super_admin"
    ORG_ADMIN   = "org_admin"
    ANALYST     = "analyst"
    VIEWER      = "viewer"


class SubscriptionPlan(str, enum.Enum):
    STARTER      = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE   = "enterprise"


class AnalysisStatus(str, enum.Enum):
    PENDING    = "pending"
    PROCESSING = "processing"
    COMPLETED  = "completed"
    FAILED     = "failed"


class AlertSeverity(str, enum.Enum):
    CRITICAL    = "critical"
    WARNING     = "warning"
    INFORMATION = "information"


class AlertStatus(str, enum.Enum):
    ACTIVE       = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED     = "resolved"


class ReportType(str, enum.Enum):
    MONTHLY  = "monthly"
    QUARTERLY= "quarterly"
    ANNUAL   = "annual"
    INCIDENT = "incident"
    CUSTOM   = "custom"
    MRV      = "mrv"  # Carbon credit verification


class ReportStatus(str, enum.Enum):
    GENERATING = "generating"
    READY      = "ready"
    FAILED     = "failed"


class NotificationChannel(str, enum.Enum):
    EMAIL   = "email"
    SMS     = "sms"
    SLACK   = "slack"
    WEBHOOK = "webhook"


# ─── ORGANIZATION ─────────────────────────
class Organization(Base):
    __tablename__ = "organizations"

    id                  = Column(Integer, primary_key=True, index=True)
    name                = Column(String(255), nullable=False)
    slug                = Column(String(100), unique=True, nullable=False, index=True)
    description         = Column(Text, nullable=True)
    logo_url            = Column(String(500), nullable=True)
    website             = Column(String(255), nullable=True)
    org_type            = Column(String(100), nullable=True)  # NGO, government, etc.

    # Subscription
    subscription_plan   = Column(Enum(SubscriptionPlan), default=SubscriptionPlan.STARTER)
    stripe_customer_id  = Column(String(255), nullable=True)
    stripe_subscription_id = Column(String(255), nullable=True)
    subscription_active = Column(Boolean, default=False)
    trial_ends_at       = Column(DateTime, nullable=True)

    # Branding (white-label)
    brand_primary_color = Column(String(7), default="#4ade80")
    report_logo_url     = Column(String(500), nullable=True)
    custom_domain       = Column(String(255), nullable=True)

    # API
    api_key             = Column(String(64), unique=True, nullable=True, index=True)

    # Timestamps
    created_at          = Column(DateTime(timezone=True), server_default=func.now())
    updated_at          = Column(DateTime(timezone=True), onupdate=func.now())
    is_active           = Column(Boolean, default=True)

    # Relationships
    users               = relationship("User", back_populates="organization")
    areas               = relationship("AreaOfInterest", back_populates="organization")
    alerts              = relationship("Alert", back_populates="organization")
    reports             = relationship("Report", back_populates="organization")
    notification_configs = relationship("NotificationConfig", back_populates="organization")


# ─── USER ─────────────────────────────────
class User(Base):
    __tablename__ = "users"

    id              = Column(Integer, primary_key=True, index=True)
    email           = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name       = Column(String(255), nullable=False)
    role            = Column(Enum(UserRole), default=UserRole.ANALYST)
    is_active       = Column(Boolean, default=True)
    is_verified     = Column(Boolean, default=False)
    avatar_url      = Column(String(500), nullable=True)
    phone           = Column(String(20), nullable=True)
    timezone        = Column(String(50), default="UTC")
    last_login_at   = Column(DateTime, nullable=True)

    # Notifications
    notify_email    = Column(Boolean, default=True)
    notify_sms      = Column(Boolean, default=False)

    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True)
    organization    = relationship("Organization", back_populates="users")

    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    updated_at      = Column(DateTime(timezone=True), onupdate=func.now())


# ─── AREA OF INTEREST ─────────────────────
class AreaOfInterest(Base):
    __tablename__ = "areas_of_interest"

    id                  = Column(Integer, primary_key=True, index=True)
    name                = Column(String(255), nullable=False)
    description         = Column(Text, nullable=True)
    color               = Column(String(7), default="#4ade80")

    # Geospatial — PostGIS polygon
    geometry            = Column(Geometry("POLYGON", srid=4326), nullable=False)
    center_lat          = Column(Float, nullable=True)
    center_lon          = Column(Float, nullable=True)
    area_ha             = Column(Float, nullable=True)  # Area in hectares
    country             = Column(String(100), nullable=True)
    region              = Column(String(100), nullable=True)

    # Monitoring config
    monitoring_active   = Column(Boolean, default=True)
    analysis_frequency_days = Column(Integer, default=5)  # Sentinel-2 revisit
    change_threshold_ha = Column(Float, nullable=True)    # Custom alert threshold
    baseline_date       = Column(DateTime, nullable=True) # When monitoring started

    # Status
    last_analysis_at    = Column(DateTime, nullable=True)
    last_alert_at       = Column(DateTime, nullable=True)
    current_forest_cover_pct = Column(Float, nullable=True)
    current_risk_level  = Column(String(20), nullable=True)  # low/medium/high/critical

    organization_id     = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    created_by_id       = Column(Integer, ForeignKey("users.id"), nullable=False)

    organization        = relationship("Organization", back_populates="areas")
    created_by          = relationship("User")
    analyses            = relationship("Analysis", back_populates="area", order_by="Analysis.analysis_date.desc()")
    alerts              = relationship("Alert", back_populates="area")

    created_at          = Column(DateTime(timezone=True), server_default=func.now())
    updated_at          = Column(DateTime(timezone=True), onupdate=func.now())


# ─── ANALYSIS (Core result from GAT model) ─
class Analysis(Base):
    __tablename__ = "analyses"

    id              = Column(Integer, primary_key=True, index=True)
    area_id         = Column(Integer, ForeignKey("areas_of_interest.id"), nullable=False)
    analysis_date   = Column(DateTime, nullable=False)   # Date of satellite image
    status          = Column(Enum(AnalysisStatus), default=AnalysisStatus.PENDING)

    # Satellite data info
    satellite       = Column(String(50), default="sentinel-2")
    image_id        = Column(String(255), nullable=True)   # GEE image ID
    cloud_cover_pct = Column(Float, nullable=True)
    raw_image_url   = Column(String(500), nullable=True)   # GCS URL

    # Land cover results (hectares for each class)
    forest_ha       = Column(Float, nullable=True)
    degraded_forest_ha = Column(Float, nullable=True)
    agriculture_ha  = Column(Float, nullable=True)
    urban_ha        = Column(Float, nullable=True)
    water_ha        = Column(Float, nullable=True)
    bare_soil_ha    = Column(Float, nullable=True)
    forest_cover_pct = Column(Float, nullable=True)

    # Change detection (vs previous analysis)
    forest_change_ha     = Column(Float, nullable=True)  # negative = loss
    forest_change_pct    = Column(Float, nullable=True)
    deforestation_ha     = Column(Float, nullable=True)  # confirmed forest→nonforest
    degradation_ha       = Column(Float, nullable=True)  # forest quality decline
    new_deforestation_geojson = Column(JSON, nullable=True)  # polygon of changed areas

    # Vegetation indices
    ndvi_mean       = Column(Float, nullable=True)
    ndvi_min        = Column(Float, nullable=True)
    evi_mean        = Column(Float, nullable=True)
    nbr_mean        = Column(Float, nullable=True)

    # Risk prediction (GAT model output)
    risk_level      = Column(String(20), nullable=True)  # low/medium/high/critical
    risk_score      = Column(Float, nullable=True)        # 0-1
    predicted_loss_30d_ha = Column(Float, nullable=True)
    predicted_loss_90d_ha = Column(Float, nullable=True)

    # Model metadata
    model_version   = Column(String(50), nullable=True)
    confidence_score = Column(Float, nullable=True)
    processing_time_s = Column(Float, nullable=True)
    error_message   = Column(Text, nullable=True)

    # Processed outputs in cloud storage
    classified_image_url = Column(String(500), nullable=True)
    change_map_url       = Column(String(500), nullable=True)

    area            = relationship("AreaOfInterest", back_populates="analyses")
    alerts          = relationship("Alert", back_populates="analysis")

    created_at      = Column(DateTime(timezone=True), server_default=func.now())


# ─── ALERT ────────────────────────────────
class Alert(Base):
    __tablename__ = "alerts"

    id              = Column(Integer, primary_key=True, index=True)
    area_id         = Column(Integer, ForeignKey("areas_of_interest.id"), nullable=False)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    analysis_id     = Column(Integer, ForeignKey("analyses.id"), nullable=True)

    title           = Column(String(255), nullable=False)
    description     = Column(Text, nullable=False)
    severity        = Column(Enum(AlertSeverity), nullable=False)
    status          = Column(Enum(AlertStatus), default=AlertStatus.ACTIVE)

    # What was detected
    change_ha       = Column(Float, nullable=True)
    change_type     = Column(String(50), nullable=True)  # deforestation, fire, degradation
    affected_geojson = Column(JSON, nullable=True)       # GeoJSON of affected polygon
    thumbnail_url   = Column(String(500), nullable=True) # Before/after image

    # Resolution tracking
    acknowledged_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    acknowledged_at    = Column(DateTime, nullable=True)
    resolved_at        = Column(DateTime, nullable=True)
    resolution_notes   = Column(Text, nullable=True)

    # Notification tracking
    notifications_sent = Column(JSON, default=list)  # list of channels notified

    area            = relationship("AreaOfInterest", back_populates="alerts")
    organization    = relationship("Organization", back_populates="alerts")
    analysis        = relationship("Analysis", back_populates="alerts")
    acknowledged_by = relationship("User", foreign_keys=[acknowledged_by_id])

    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    updated_at      = Column(DateTime(timezone=True), onupdate=func.now())


# ─── REPORT ───────────────────────────────
class Report(Base):
    __tablename__ = "reports"

    id              = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    title           = Column(String(255), nullable=False)
    report_type     = Column(Enum(ReportType), nullable=False)
    status          = Column(Enum(ReportStatus), default=ReportStatus.GENERATING)

    # Date range covered
    period_start    = Column(DateTime, nullable=False)
    period_end      = Column(DateTime, nullable=False)

    # Which areas are included (null = all org areas)
    area_ids        = Column(JSON, nullable=True)

    # Output
    pdf_url         = Column(String(500), nullable=True)
    file_size_bytes = Column(BigInteger, nullable=True)

    # Report content summary (for preview)
    summary         = Column(JSON, nullable=True)

    generated_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    error_message   = Column(Text, nullable=True)

    organization    = relationship("Organization", back_populates="reports")
    generated_by    = relationship("User")

    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    updated_at      = Column(DateTime(timezone=True), onupdate=func.now())


# ─── NOTIFICATION CONFIG ──────────────────
class NotificationConfig(Base):
    __tablename__ = "notification_configs"

    id              = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False)
    channel         = Column(Enum(NotificationChannel), nullable=False)
    is_active       = Column(Boolean, default=True)

    # Channel-specific config
    email_addresses = Column(JSON, nullable=True)   # list of emails
    phone_numbers   = Column(JSON, nullable=True)   # list of phones for SMS
    slack_webhook_url = Column(String(500), nullable=True)
    webhook_url     = Column(String(500), nullable=True)
    webhook_secret  = Column(String(255), nullable=True)

    # Which severities trigger this channel
    alert_severities = Column(JSON, default=["critical", "warning"])

    organization    = relationship("Organization", back_populates="notification_configs")
    created_at      = Column(DateTime(timezone=True), server_default=func.now())


# ─── AUDIT LOG ────────────────────────────
class AuditLog(Base):
    __tablename__ = "audit_logs"

    id              = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=True)
    user_id         = Column(Integer, ForeignKey("users.id"), nullable=True)
    action          = Column(String(100), nullable=False)
    resource_type   = Column(String(50), nullable=True)
    resource_id     = Column(Integer, nullable=True)
    details         = Column(JSON, nullable=True)
    ip_address      = Column(String(45), nullable=True)
    user_agent      = Column(String(500), nullable=True)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())
