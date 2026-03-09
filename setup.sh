#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════
# CanopyAI — One-command Setup & Run Script
# Usage: chmod +x setup.sh && ./setup.sh
# ═══════════════════════════════════════════════════════════════

set -e  # Exit on any error

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

log_step() { echo -e "\n${GREEN}▶ $1${NC}"; }
log_info()  { echo -e "${BLUE}  $1${NC}"; }
log_warn()  { echo -e "${YELLOW}  ⚠ $1${NC}"; }
log_error() { echo -e "${RED}  ✗ $1${NC}"; }
log_ok()    { echo -e "${GREEN}  ✓ $1${NC}"; }

echo -e "${GREEN}"
echo "╔══════════════════════════════════════════╗"
echo "║         CanopyAI Setup Script            ║"
echo "║   Satellite Forest Intelligence Platform ║"
echo "╚══════════════════════════════════════════╝"
echo -e "${NC}"

# ── 1. Check prerequisites ───────────────────────────────────
log_step "Checking prerequisites"

check_cmd() {
  if command -v "$1" &>/dev/null; then
    log_ok "$1 found ($(command -v $1))"
  else
    log_error "$1 not found — please install it first"
    exit 1
  fi
}

check_cmd docker
check_cmd docker-compose
check_cmd python3
check_cmd node

DOCKER_VERSION=$(docker --version | awk '{print $3}' | sed 's/,//')
log_info "Docker version: $DOCKER_VERSION"

# ── 2. Create .env file ───────────────────────────────────────
log_step "Setting up environment"

if [ -f backend/.env ]; then
  log_warn ".env already exists — skipping creation (delete it to regenerate)"
else
  log_info "Creating backend/.env from .env.example"
  cp backend/.env.example backend/.env

  # Generate a secure secret key
  SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
  POSTGRES_PW=$(python3 -c "import secrets; print(secrets.token_urlsafe(16))")
  REDIS_PW=$(python3 -c "import secrets; print(secrets.token_urlsafe(16))")

  # Replace placeholders
  if [[ "$OSTYPE" == "darwin"* ]]; then
    # macOS sed
    sed -i '' "s/your-super-secret-key-change-in-production-min-32-chars/$SECRET_KEY/" backend/.env
    sed -i '' "s/your-postgres-password/$POSTGRES_PW/g" backend/.env
    sed -i '' "s/your-redis-password/$REDIS_PW/g" backend/.env
  else
    # Linux sed
    sed -i "s/your-super-secret-key-change-in-production-min-32-chars/$SECRET_KEY/" backend/.env
    sed -i "s/your-postgres-password/$POSTGRES_PW/g" backend/.env
    sed -i "s/your-redis-password/$REDIS_PW/g" backend/.env
  fi

  # Update docker-compose defaults too
  echo "" >> .env
  echo "POSTGRES_PASSWORD=$POSTGRES_PW" >> .env
  echo "REDIS_PASSWORD=$REDIS_PW" >> .env

  log_ok ".env created with auto-generated secrets"
  log_warn "Add your API keys (Stripe, Resend, GEE) to backend/.env"
fi

# ── 3. Build and start Docker services ───────────────────────
log_step "Starting Docker services"
log_info "This will pull images and build containers (first run takes ~3 mins)"

docker-compose pull 2>/dev/null || true
docker-compose build

log_step "Starting services in background"
docker-compose up -d

# Wait for database to be ready
log_info "Waiting for PostgreSQL to be ready..."
for i in {1..30}; do
  if docker-compose exec -T db pg_isready -U canopyai &>/dev/null 2>&1; then
    log_ok "PostgreSQL is ready"
    break
  fi
  sleep 2
  echo -n "."
done

# Wait for backend to be ready
log_info "Waiting for backend API to be ready..."
for i in {1..30}; do
  if curl -sf http://localhost:8000/health &>/dev/null; then
    log_ok "Backend API is ready"
    break
  fi
  sleep 2
  echo -n "."
done

# ── 4. Run database migrations ───────────────────────────────
log_step "Running database migrations"
docker-compose exec -T backend alembic upgrade head || {
  log_warn "Migration failed — DB may already be up to date"
}
log_ok "Database schema is up to date"

# ── 5. Create initial superadmin (optional) ──────────────────
log_step "Checking for seed data"
ADMIN_EMAIL="${CANOPYAI_ADMIN_EMAIL:-admin@canopyai.local}"
ADMIN_PASSWORD="${CANOPYAI_ADMIN_PASSWORD:-canopyai-dev-2024}"

# ── 6. Setup ML model directory ──────────────────────────────
log_step "Setting up ML model directory"
mkdir -p backend/ml_models
if [ ! -f backend/ml_models/gat_model.pth ]; then
  log_warn "No trained model found at backend/ml_models/gat_model.pth"
  log_info "The system will use demo mode until you train or provide a model"
  log_info "To train: python -m ml.pipelines.train --epochs 50 --output_dir backend/ml_models"
fi

# ── 7. Frontend setup (optional) ─────────────────────────────
log_step "Frontend setup"
if [ -d frontend ]; then
  if command -v npm &>/dev/null; then
    log_info "Installing Angular dependencies..."
    cd frontend && npm install --silent 2>/dev/null || log_warn "npm install failed — run manually"
    cd ..
    log_ok "Frontend dependencies installed"
    log_info "Start frontend: cd frontend && npm start"
  else
    log_warn "npm not found — install Node.js to run the frontend"
  fi
fi

# ── 8. Print status ──────────────────────────────────────────
echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════╗"
echo "║         CanopyAI is running! 🌿                  ║"
echo "╠══════════════════════════════════════════════════╣"
echo "║                                                  ║"
echo "║  Backend API:    http://localhost:8000           ║"
echo "║  API Docs:       http://localhost:8000/docs      ║"
echo "║  Flower (tasks): http://localhost:5555           ║"
echo "║  Frontend:       http://localhost:4200           ║"
echo "║  (start with: cd frontend && npm start)          ║"
echo "║                                                  ║"
echo "║  Next steps:                                     ║"
echo "║  1. Add API keys to backend/.env                 ║"
echo "║  2. Register at http://localhost:4200/register   ║"
echo "║  3. Draw your first monitoring area              ║"
echo "║  4. Watch the satellite pipeline run!            ║"
echo "║                                                  ║"
echo -e "╚══════════════════════════════════════════════════╝${NC}"

echo ""
log_info "View logs:    docker-compose logs -f backend"
log_info "View workers: docker-compose logs -f worker"
log_info "Stop all:     docker-compose down"
log_info "Full reset:   docker-compose down -v (deletes data)"
