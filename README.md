# CanopyAI — Satellite Forest Intelligence Platform

AI-powered deforestation monitoring and vegetation analysis from satellite imagery.

## Architecture Overview

```
canopyai-system/
├── backend/          # FastAPI Python backend
│   └── app/
│       ├── api/      # REST API routes
│       ├── core/     # Config, security, settings
│       ├── db/       # Database connection & session
│       ├── models/   # SQLAlchemy ORM models
│       ├── schemas/  # Pydantic request/response schemas
│       ├── services/ # Business logic layer
│       ├── tasks/    # Celery background jobs
│       └── utils/    # Helpers, geospatial utilities
├── ml/               # ML pipeline & GAT model
│   ├── models/       # Model architecture & weights
│   └── pipelines/    # Satellite data processing
├── frontend/         # Angular dashboard
└── infrastructure/   # Docker, Nginx, scripts
```

## Quick Start

```bash
# 1. Clone and configure
cp backend/.env.example backend/.env
# Fill in your API keys

# 2. Start all services
docker-compose up -d

# 3. Run database migrations
docker-compose exec backend alembic upgrade head

# 4. Access
# API:       http://localhost:8000
# API Docs:  http://localhost:8000/docs
# Frontend:  http://localhost:4200
# Flower:    http://localhost:5555
```

## Tech Stack

- **Backend**: FastAPI, PostgreSQL + PostGIS, Redis, Celery
- **ML**: PyTorch, TorchGeo, Google Earth Engine
- **Frontend**: Angular, Leaflet.js, Chart.js
- **Infrastructure**: Docker, Nginx

## Environment Variables

See `backend/.env.example` for all required variables.
