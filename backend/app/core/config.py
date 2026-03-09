"""
CanopyAI — Application Configuration
All settings loaded from environment variables
"""
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):

    # ─── APP ──────────────────────────────
    APP_NAME: str = "CanopyAI"
    APP_ENV: str = "development"
    SECRET_KEY: str = "supersecretkeygyanko"
    DEBUG: bool = False
    ALLOWED_ORIGINS: List[str] = ["http://localhost:4200"]

    # ─── DATABASE ─────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://postgres:root@localhost:5432/canopy"

    # ─── REDIS ────────────────────────────
    REDIS_URL: str = "redis-16350.c262.us-east-1-3.ec2.cloud.redislabs.com:16350"
    CELERY_BROKER_URL: str = "redis-16350.c262.us-east-1-3.ec2.cloud.redislabs.com:16350"
    CELERY_RESULT_BACKEND: str = "redis-16350.c262.us-east-1-3.ec2.cloud.redislabs.com:16350"

    # ─── JWT ──────────────────────────────
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    ALGORITHM: str = "HS256"

    # ─── GOOGLE EARTH ENGINE ──────────────
    GEE_SERVICE_ACCOUNT: str = "canopy@mangrovesummer.iam.gserviceaccount.com"
    GEE_PRIVATE_KEY_PATH: str = "app/credentials.json"
    GEE_PROJECT_ID: str = "mangrovesummer"

    # ─── CLOUD STORAGE ────────────────────
    STORAGE_PROVIDER: str = "gcs"
    GCS_BUCKET_NAME: str = ""
    GCS_CREDENTIALS_PATH: str = ""

    # ─── STRIPE ───────────────────────────
    STRIPE_SECRET_KEY: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_STARTER_PRICE_ID: str = ""
    STRIPE_PROFESSIONAL_PRICE_ID: str = ""
    STRIPE_ENTERPRISE_PRICE_ID: str = ""

    # ─── EMAIL ────────────────────────────
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = "alerts@canopyai.io"
    EMAIL_FROM_NAME: str = "CanopyAI"

    # ─── TWILIO ───────────────────────────
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""

    # ─── SENTRY ───────────────────────────
    SENTRY_DSN: str = ""

    # ─── ML ───────────────────────────────
    MODEL_PATH: str = "/app/ml_models/gat_model.pth"
    MODEL_DEVICE: str = "cpu"
    INFERENCE_BATCH_SIZE: int = 8
    CLOUD_THRESHOLD: float = 0.3

    # ─── ALERTS ───────────────────────────
    DEFAULT_CHANGE_THRESHOLD_HA: float = 5.0
    ALERT_COOLDOWN_HOURS: int = 24

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()


# ─── SUBSCRIPTION PLANS ───────────────────
PLAN_LIMITS = {
    "starter": {
        "max_areas": 3,
        "report_frequency": "monthly",
        "api_access": False,
        "price_id": settings.STRIPE_STARTER_PRICE_ID,
        "price_monthly": 299,
    },
    "professional": {
        "max_areas": 10,
        "report_frequency": "weekly",
        "api_access": True,
        "price_id": settings.STRIPE_PROFESSIONAL_PRICE_ID,
        "price_monthly": 699,
    },
    "enterprise": {
        "max_areas": -1,  # unlimited
        "report_frequency": "daily",
        "api_access": True,
        "price_id": settings.STRIPE_ENTERPRISE_PRICE_ID,
        "price_monthly": 1999,
    },
}
