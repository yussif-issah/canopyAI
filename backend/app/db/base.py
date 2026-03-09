"""
CanopyAI — SQLAlchemy Base for Alembic
Import all models here so Alembic can find them for migrations.
"""
from models.models import Base  # noqa: F401 - must be here for Alembic

# Re-export Base for import convenience
__all__ = ["Base"]
