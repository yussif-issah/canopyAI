"""
CanopyAI — Alembic Initial Migration
Creates all tables with PostGIS support
"""
"""initial schema

Revision ID: 001_initial
"""
from alembic import op
import sqlalchemy as sa
import geoalchemy2

def upgrade():
    # Enable PostGIS
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis_topology")

    # Organizations
    op.create_table("organizations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(100), unique=True, nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("logo_url", sa.String(500)),
        sa.Column("website", sa.String(255)),
        sa.Column("org_type", sa.String(100)),
        sa.Column("subscription_plan", sa.String(50), default="starter"),
        sa.Column("stripe_customer_id", sa.String(255)),
        sa.Column("stripe_subscription_id", sa.String(255)),
        sa.Column("subscription_active", sa.Boolean, default=False),
        sa.Column("trial_ends_at", sa.DateTime),
        sa.Column("brand_primary_color", sa.String(7), default="#4ade80"),
        sa.Column("report_logo_url", sa.String(500)),
        sa.Column("custom_domain", sa.String(255)),
        sa.Column("api_key", sa.String(64), unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        sa.Column("is_active", sa.Boolean, default=True),
    )

    # Users
    op.create_table("users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("role", sa.String(50), default="analyst"),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("is_verified", sa.Boolean, default=False),
        sa.Column("avatar_url", sa.String(500)),
        sa.Column("phone", sa.String(20)),
        sa.Column("timezone", sa.String(50), default="UTC"),
        sa.Column("last_login_at", sa.DateTime),
        sa.Column("notify_email", sa.Boolean, default=True),
        sa.Column("notify_sms", sa.Boolean, default=False),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )

    # Areas of interest (with PostGIS geometry)
    op.create_table("areas_of_interest",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("color", sa.String(7), default="#4ade80"),
        sa.Column("geometry", geoalchemy2.Geometry("POLYGON", srid=4326), nullable=False),
        sa.Column("center_lat", sa.Float),
        sa.Column("center_lon", sa.Float),
        sa.Column("area_ha", sa.Float),
        sa.Column("country", sa.String(100)),
        sa.Column("region", sa.String(100)),
        sa.Column("monitoring_active", sa.Boolean, default=True),
        sa.Column("analysis_frequency_days", sa.Integer, default=5),
        sa.Column("change_threshold_ha", sa.Float),
        sa.Column("baseline_date", sa.DateTime),
        sa.Column("last_analysis_at", sa.DateTime),
        sa.Column("last_alert_at", sa.DateTime),
        sa.Column("current_forest_cover_pct", sa.Float),
        sa.Column("current_risk_level", sa.String(20)),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("created_by_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )

    # Create spatial index on geometry
    op.create_index(
        "idx_areas_geometry",
        "areas_of_interest",
        ["geometry"],
        postgresql_using="gist",
    )

    # Analyses
    op.create_table("analyses",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("area_id", sa.Integer, sa.ForeignKey("areas_of_interest.id"), nullable=False),
        sa.Column("analysis_date", sa.DateTime, nullable=False),
        sa.Column("status", sa.String(50), default="pending"),
        sa.Column("satellite", sa.String(50), default="sentinel-2"),
        sa.Column("image_id", sa.String(255)),
        sa.Column("cloud_cover_pct", sa.Float),
        sa.Column("raw_image_url", sa.String(500)),
        sa.Column("forest_ha", sa.Float),
        sa.Column("degraded_forest_ha", sa.Float),
        sa.Column("agriculture_ha", sa.Float),
        sa.Column("urban_ha", sa.Float),
        sa.Column("water_ha", sa.Float),
        sa.Column("bare_soil_ha", sa.Float),
        sa.Column("forest_cover_pct", sa.Float),
        sa.Column("forest_change_ha", sa.Float),
        sa.Column("forest_change_pct", sa.Float),
        sa.Column("deforestation_ha", sa.Float),
        sa.Column("degradation_ha", sa.Float),
        sa.Column("new_deforestation_geojson", sa.JSON),
        sa.Column("ndvi_mean", sa.Float),
        sa.Column("ndvi_min", sa.Float),
        sa.Column("evi_mean", sa.Float),
        sa.Column("nbr_mean", sa.Float),
        sa.Column("risk_level", sa.String(20)),
        sa.Column("risk_score", sa.Float),
        sa.Column("predicted_loss_30d_ha", sa.Float),
        sa.Column("predicted_loss_90d_ha", sa.Float),
        sa.Column("model_version", sa.String(50)),
        sa.Column("confidence_score", sa.Float),
        sa.Column("processing_time_s", sa.Float),
        sa.Column("error_message", sa.Text),
        sa.Column("classified_image_url", sa.String(500)),
        sa.Column("change_map_url", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # Alerts
    op.create_table("alerts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("area_id", sa.Integer, sa.ForeignKey("areas_of_interest.id"), nullable=False),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("analysis_id", sa.Integer, sa.ForeignKey("analyses.id")),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("severity", sa.String(50), nullable=False),
        sa.Column("status", sa.String(50), default="active"),
        sa.Column("change_ha", sa.Float),
        sa.Column("change_type", sa.String(50)),
        sa.Column("affected_geojson", sa.JSON),
        sa.Column("thumbnail_url", sa.String(500)),
        sa.Column("acknowledged_by_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("acknowledged_at", sa.DateTime),
        sa.Column("resolved_at", sa.DateTime),
        sa.Column("resolution_notes", sa.Text),
        sa.Column("notifications_sent", sa.JSON, default=list),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )

    # Reports
    op.create_table("reports",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("report_type", sa.String(50), nullable=False),
        sa.Column("status", sa.String(50), default="generating"),
        sa.Column("period_start", sa.DateTime, nullable=False),
        sa.Column("period_end", sa.DateTime, nullable=False),
        sa.Column("area_ids", sa.JSON),
        sa.Column("pdf_url", sa.String(500)),
        sa.Column("file_size_bytes", sa.BigInteger),
        sa.Column("summary", sa.JSON),
        sa.Column("generated_by_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("error_message", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
    )

    # Notification configs
    op.create_table("notification_configs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("channel", sa.String(50), nullable=False),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("email_addresses", sa.JSON),
        sa.Column("phone_numbers", sa.JSON),
        sa.Column("slack_webhook_url", sa.String(500)),
        sa.Column("webhook_url", sa.String(500)),
        sa.Column("webhook_secret", sa.String(255)),
        sa.Column("alert_severities", sa.JSON, default=["critical", "warning"]),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # Audit logs
    op.create_table("audit_logs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id")),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id")),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(50)),
        sa.Column("resource_id", sa.Integer),
        sa.Column("details", sa.JSON),
        sa.Column("ip_address", sa.String(45)),
        sa.Column("user_agent", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # Indexes for performance
    op.create_index("idx_analyses_area_date", "analyses", ["area_id", "analysis_date"])
    op.create_index("idx_alerts_org_status",  "alerts",   ["organization_id", "status"])
    op.create_index("idx_users_email",        "users",    ["email"])
    op.create_index("idx_orgs_api_key",       "organizations", ["api_key"])


def downgrade():
    op.drop_table("audit_logs")
    op.drop_table("notification_configs")
    op.drop_table("reports")
    op.drop_table("alerts")
    op.drop_table("analyses")
    op.drop_table("areas_of_interest")
    op.drop_table("users")
    op.drop_table("organizations")
