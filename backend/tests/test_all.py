"""
CanopyAI — Full Backend Test Suite
Tests all API endpoints, services, and utilities.
Run with: pytest backend/tests/ -v
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from unittest.mock import patch, AsyncMock, MagicMock
import json
from datetime import datetime, timedelta

# ─── TEST DATABASE (SQLite for speed) ─────
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_canopyai.db"


@pytest.fixture(scope="session")
def event_loop_policy():
    import asyncio
    return asyncio.DefaultEventLoopPolicy()


@pytest_asyncio.fixture(scope="function")
async def test_db():
    """Create a fresh test database for each test."""
    from app.models.models import Base
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with SessionLocal() as session:
        yield session
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def client(test_db):
    """AsyncClient with test database injected."""
    from app.main import app
    from app.db.session import get_db

    async def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


# ─────────────────────────────────────────
# AUTH TESTS
# ─────────────────────────────────────────

@pytest.mark.asyncio
class TestAuth:

    async def test_register_success(self, client):
        resp = await client.post("/api/v1/auth/register", json={
            "full_name": "Gyanko Yussif",
            "email":     "gyanko@test.com",
            "password":  "SecurePass123!",
            "org_name":  "Forest Watch NGO",
            "org_type":  "NGO",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["role"] == "org_admin"

    async def test_register_duplicate_email(self, client):
        payload = {
            "full_name": "User A", "email": "dup@test.com",
            "password": "Pass123!", "org_name": "Org A",
        }
        await client.post("/api/v1/auth/register", json=payload)
        resp = await client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 400
        assert "already registered" in resp.json()["detail"]

    async def test_login_success(self, client):
        await client.post("/api/v1/auth/register", json={
            "full_name": "Login User", "email": "login@test.com",
            "password": "MyPassword1!", "org_name": "My Org",
        })
        resp = await client.post("/api/v1/auth/login", json={
            "email": "login@test.com", "password": "MyPassword1!",
        })
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    async def test_login_wrong_password(self, client):
        await client.post("/api/v1/auth/register", json={
            "full_name": "User", "email": "user@test.com",
            "password": "CorrectPass1!", "org_name": "Org",
        })
        resp = await client.post("/api/v1/auth/login", json={
            "email": "user@test.com", "password": "WrongPassword!",
        })
        assert resp.status_code == 401

    async def test_get_me(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Me User", "email": "me@test.com",
            "password": "Pass123!", "org_name": "My NGO",
        })
        token = reg.json()["access_token"]
        resp  = await client.get("/api/v1/auth/me",
                                  headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 200
        assert resp.json()["email"] == "me@test.com"

    async def test_token_refresh(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Refresh User", "email": "refresh@test.com",
            "password": "Pass123!", "org_name": "Org",
        })
        refresh_token = reg.json()["refresh_token"]
        resp = await client.post("/api/v1/auth/refresh",
                                  json={"refresh_token": refresh_token})
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    async def test_protected_without_token(self, client):
        resp = await client.get("/api/v1/areas")
        assert resp.status_code == 403

    async def test_invalid_token(self, client):
        resp = await client.get("/api/v1/areas",
                                 headers={"Authorization": "Bearer invalid.token.here"})
        assert resp.status_code == 401


# ─────────────────────────────────────────
# AREA OF INTEREST TESTS
# ─────────────────────────────────────────

@pytest.mark.asyncio
class TestAreas:

    SAMPLE_POLYGON = {
        "type": "Polygon",
        "coordinates": [[
            [-60.0, -3.0], [-59.0, -3.0],
            [-59.0, -2.0], [-60.0, -2.0], [-60.0, -3.0]
        ]]
    }

    async def _register_and_login(self, client, email="area@test.com"):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Area User", "email": email,
            "password": "Pass123!", "org_name": "Test NGO",
        })
        return {"Authorization": f"Bearer {reg.json()['access_token']}"}

    async def test_list_areas_empty(self, client):
        headers = await self._register_and_login(client)
        resp    = await client.get("/api/v1/areas", headers=headers)
        assert resp.status_code == 200
        assert resp.json() == []

    async def test_create_area(self, client):
        headers = await self._register_and_login(client, "create_area@test.com")
        resp = await client.post("/api/v1/areas", headers=headers, json={
            "name":             "Amazon Test Zone",
            "description":      "Test monitoring area",
            "geometry_geojson": self.SAMPLE_POLYGON,
            "monitoring_active": True,
            "change_threshold_ha": 5.0,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Amazon Test Zone"
        assert data["monitoring_active"] is True
        assert data["area_ha"] > 0
        assert data["center_lat"] is not None

    async def test_create_invalid_geometry(self, client):
        headers = await self._register_and_login(client, "inv_geo@test.com")
        resp = await client.post("/api/v1/areas", headers=headers, json={
            "name": "Bad Area",
            "geometry_geojson": {"type": "Point", "coordinates": [0, 0]},
        })
        assert resp.status_code == 400

    async def test_get_area(self, client):
        headers = await self._register_and_login(client, "get_area@test.com")
        create  = await client.post("/api/v1/areas", headers=headers, json={
            "name": "Get Test", "geometry_geojson": self.SAMPLE_POLYGON,
        })
        area_id = create.json()["id"]
        resp    = await client.get(f"/api/v1/areas/{area_id}", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["id"] == area_id

    async def test_get_nonexistent_area(self, client):
        headers = await self._register_and_login(client, "noex@test.com")
        resp    = await client.get("/api/v1/areas/99999", headers=headers)
        assert resp.status_code == 404

    async def test_update_area(self, client):
        headers = await self._register_and_login(client, "upd_area@test.com")
        create  = await client.post("/api/v1/areas", headers=headers, json={
            "name": "Before Update", "geometry_geojson": self.SAMPLE_POLYGON,
        })
        area_id = create.json()["id"]
        resp    = await client.patch(f"/api/v1/areas/{area_id}", headers=headers, json={
            "name": "After Update",
            "change_threshold_ha": 10.0,
        })
        assert resp.status_code == 200
        assert resp.json()["name"] == "After Update"

    async def test_delete_area(self, client):
        headers = await self._register_and_login(client, "del_area@test.com")
        create  = await client.post("/api/v1/areas", headers=headers, json={
            "name": "To Delete", "geometry_geojson": self.SAMPLE_POLYGON,
        })
        area_id = create.json()["id"]
        resp    = await client.delete(f"/api/v1/areas/{area_id}", headers=headers)
        assert resp.status_code == 204
        resp2   = await client.get(f"/api/v1/areas/{area_id}", headers=headers)
        assert resp2.status_code == 404

    async def test_cannot_access_other_org_area(self, client):
        h1 = await self._register_and_login(client, "org1@test.com")
        h2 = await self._register_and_login(client, "org2@test.com")
        create  = await client.post("/api/v1/areas", headers=h1, json={
            "name": "Private Area", "geometry_geojson": self.SAMPLE_POLYGON,
        })
        area_id = create.json()["id"]
        resp    = await client.get(f"/api/v1/areas/{area_id}", headers=h2)
        assert resp.status_code == 404

    async def test_trigger_manual_analysis(self, client):
        headers = await self._register_and_login(client, "analyze@test.com")
        create  = await client.post("/api/v1/areas", headers=headers, json={
            "name": "Analyze Me", "geometry_geojson": self.SAMPLE_POLYGON,
        })
        area_id = create.json()["id"]
        with patch("app.api.routes.areas.run_area_analysis") as mock_task:
            mock_task.apply_async.return_value = MagicMock(id="task-123")
            resp = await client.post(f"/api/v1/areas/{area_id}/analyze", headers=headers)
            assert resp.status_code == 200
            assert resp.json()["status"] == "queued"


# ─────────────────────────────────────────
# ALERTS TESTS
# ─────────────────────────────────────────

@pytest.mark.asyncio
class TestAlerts:

    async def _setup(self, client, email="alert@test.com"):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Alert User", "email": email,
            "password": "Pass123!", "org_name": "Alert Org",
        })
        data = reg.json()
        return {"Authorization": f"Bearer {data['access_token']}"}, data["org_id"]

    async def _create_test_alert(self, test_db, org_id: int, area_id: int = 1):
        from app.models.models import Alert, AlertSeverity, AlertStatus
        alert = Alert(
            area_id=area_id,
            organization_id=org_id,
            title="Test Deforestation Alert",
            description="5.2 hectares of forest loss detected.",
            severity=AlertSeverity.WARNING,
            status=AlertStatus.ACTIVE,
            change_ha=5.2,
            change_type="deforestation",
        )
        test_db.add(alert)
        await test_db.commit()
        await test_db.refresh(alert)
        return alert

    async def test_list_alerts_empty(self, client, test_db):
        headers, _ = await self._setup(client)
        resp = await client.get("/api/v1/alerts", headers=headers)
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    async def test_health_endpoint(self, client):
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"


# ─────────────────────────────────────────
# DASHBOARD TESTS
# ─────────────────────────────────────────

@pytest.mark.asyncio
class TestDashboard:

    async def test_dashboard_returns_correct_shape(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Dash User", "email": "dash@test.com",
            "password": "Pass123!", "org_name": "Dash Org",
        })
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        resp    = await client.get("/api/v1/dashboard", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "stats" in data
        assert "areas" in data
        assert "active_alerts" in data
        assert "trend" in data
        assert "total_areas" in data["stats"]
        assert "active_alerts" in data["stats"]


# ─────────────────────────────────────────
# REPORTS TESTS
# ─────────────────────────────────────────

@pytest.mark.asyncio
class TestReports:

    async def test_create_report(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Report User", "email": "report@test.com",
            "password": "Pass123!", "org_name": "Report Org",
        })
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        with patch("app.api.routes.reports.generate_report_task") as mock_task:
            mock_task.apply_async.return_value = MagicMock(id="task-456")
            resp = await client.post("/api/v1/reports", headers=headers, json={
                "title":        "Monthly Report — January 2025",
                "report_type":  "monthly",
                "period_start": "2025-01-01T00:00:00",
                "period_end":   "2025-01-31T23:59:59",
            })
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Monthly Report — January 2025"
        assert data["status"] == "generating"

    async def test_list_reports(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Report Lister", "email": "rlist@test.com",
            "password": "Pass123!", "org_name": "Report List Org",
        })
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        resp    = await client.get("/api/v1/reports", headers=headers)
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


# ─────────────────────────────────────────
# ORGANIZATIONS TESTS
# ─────────────────────────────────────────

@pytest.mark.asyncio
class TestOrganizations:

    async def test_get_my_org(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Org User", "email": "orgme@test.com",
            "password": "Pass123!", "org_name": "My Special Org",
        })
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        resp    = await client.get("/api/v1/organizations/me", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "My Special Org"
        assert data["subscription_plan"] == "starter"

    async def test_update_org(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Update Org User", "email": "orgupd@test.com",
            "password": "Pass123!", "org_name": "Updatable Org",
        })
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        resp    = await client.patch("/api/v1/organizations/me", headers=headers, json={
            "description":      "We monitor forests in West Africa.",
            "brand_primary_color": "#16a34a",
        })
        assert resp.status_code == 200

    async def test_generate_api_key(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "API Key User", "email": "apikey@test.com",
            "password": "Pass123!", "org_name": "API Key Org",
        })
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        resp    = await client.post("/api/v1/organizations/me/api-key", headers=headers)
        assert resp.status_code == 200
        assert "api_key" in resp.json()
        assert len(resp.json()["api_key"]) > 20

    async def test_add_notification_config(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Notif User", "email": "notif@test.com",
            "password": "Pass123!", "org_name": "Notif Org",
        })
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        resp    = await client.post("/api/v1/organizations/me/notifications",
                                    headers=headers, json={
            "channel":          "email",
            "email_addresses":  ["alerts@example.org", "team@example.org"],
            "alert_severities": ["critical", "warning"],
        })
        assert resp.status_code == 201
        assert resp.json()["channel"] == "email"


# ─────────────────────────────────────────
# USERS TESTS
# ─────────────────────────────────────────

@pytest.mark.asyncio
class TestUsers:

    async def test_list_org_users(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Users Admin", "email": "usersadmin@test.com",
            "password": "Pass123!", "org_name": "Users Org",
        })
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        resp    = await client.get("/api/v1/users", headers=headers)
        assert resp.status_code == 200
        users = resp.json()
        assert len(users) == 1  # just the admin
        assert users[0]["email"] == "usersadmin@test.com"

    async def test_update_profile(self, client):
        reg = await client.post("/api/v1/auth/register", json={
            "full_name": "Profile User", "email": "profile@test.com",
            "password": "Pass123!", "org_name": "Profile Org",
        })
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        resp    = await client.patch("/api/v1/users/me", headers=headers, json={
            "full_name": "Updated Name",
            "timezone":  "America/New_York",
            "notify_sms": True,
        })
        assert resp.status_code == 200
        assert resp.json()["full_name"] == "Updated Name"


# ─────────────────────────────────────────
# UTILITY TESTS
# ─────────────────────────────────────────

class TestGeoUtils:

    def test_compute_area_ha(self):
        from app.utils.geo import compute_area_ha
        geojson = {
            "type": "Polygon",
            "coordinates": [[
                [-60.0, -3.0], [-59.0, -3.0],
                [-59.0, -2.0], [-60.0, -2.0], [-60.0, -3.0]
            ]]
        }
        area = compute_area_ha(geojson)
        assert 1_000_000 < area < 1_500_000  # ~1.1M ha for 1°×1° near equator

    def test_get_centroid(self):
        from app.utils.geo import get_centroid
        geojson = {
            "type": "Polygon",
            "coordinates": [[
                [0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0], [0.0, 0.0]
            ]]
        }
        lat, lon = get_centroid(geojson)
        assert abs(lat - 0.5) < 0.01
        assert abs(lon - 0.5) < 0.01

    def test_validate_valid_polygon(self):
        from app.utils.geo import validate_polygon
        geojson = {
            "type": "Polygon",
            "coordinates": [[
                [-60.0, -3.0], [-59.0, -3.0],
                [-59.0, -2.0], [-60.0, -2.0], [-60.0, -3.0]
            ]]
        }
        valid, msg = validate_polygon(geojson)
        assert valid is True
        assert msg is None

    def test_validate_invalid_type(self):
        from app.utils.geo import validate_polygon
        valid, msg = validate_polygon({"type": "Point", "coordinates": [0, 0]})
        assert valid is False
        assert "Polygon" in msg

    def test_bounding_box(self):
        from app.utils.geo import get_bounding_box
        geojson = {
            "type": "Polygon",
            "coordinates": [[
                [-60.0, -3.0], [-59.0, -3.0],
                [-59.0, -2.0], [-60.0, -2.0], [-60.0, -3.0]
            ]]
        }
        bb = get_bounding_box(geojson)
        assert bb["minLon"] == pytest.approx(-60.0)
        assert bb["maxLon"] == pytest.approx(-59.0)


# ─────────────────────────────────────────
# ML MODEL TESTS
# ─────────────────────────────────────────

class TestGATModel:

    def test_model_forward_pass(self):
        import torch
        from ml.models.gat_model import GridAttentionTransformer

        model = GridAttentionTransformer(embed_dim=64, num_heads=4, num_layers=2)
        model.eval()

        # Small batch for speed
        B, T, C, H, W = 1, 3, 10, 64, 64
        x = torch.rand(B, T, C, H, W)

        with torch.no_grad():
            logits, risk = model(x)

        assert logits.shape == (B, 6, H, W)   # 6 land cover classes
        assert risk.shape   == (B, 1)
        assert 0 <= risk.item() <= 1

    def test_model_inference_service(self):
        import numpy as np
        from ml.models.gat_model import ModelInferenceService

        band_arrays = [
            np.random.rand(10, 256, 256).astype(np.float32)
            for _ in range(6)
        ]
        result = ModelInferenceService.run_inference(band_arrays, area_ha=1000)
        assert "land_cover_ha" in result
        assert "forest_cover_pct" in result
        assert "risk_level" in result
        assert result["risk_level"] in ("low", "medium", "high", "critical")
        assert 0 <= result["risk_score"] <= 1

    def test_demo_inference(self):
        from ml.models.gat_model import ModelInferenceService
        result = ModelInferenceService.generate_demo_inference(area_ha=5000)
        assert result["model_version"] == "GAT-v1.0-demo"
        lc = result["land_cover_ha"]
        assert sum(lc.values()) == pytest.approx(5000, rel=0.1)

    def test_prepare_input_shape(self):
        import numpy as np
        import torch
        from ml.models.gat_model import ModelInferenceService

        arrays  = [np.random.rand(10, 100, 150).astype(np.float32) for _ in range(4)]
        tensor  = ModelInferenceService.prepare_input(arrays, patch_size=64)
        assert tensor.shape == (1, 4, 10, 64, 64)


# ─────────────────────────────────────────
# TRAINING PIPELINE TESTS
# ─────────────────────────────────────────

class TestTrainingPipeline:

    def test_synthetic_dataset(self):
        from ml.pipelines.train import Sentinel2ForestDataset
        ds = Sentinel2ForestDataset(data_dir="/nonexistent", augment=False)
        assert len(ds) == 100  # synthetic fallback

        x, label, mask = ds[0]
        assert x.shape     == (6, 10, 256, 256)
        assert label.shape == (256, 256)
        assert mask.shape  == (6,)
        assert x.dtype     == torch.float32
        assert label.dtype == torch.int64

    def test_combined_loss(self):
        import torch
        from ml.pipelines.train import CombinedLoss

        loss_fn = CombinedLoss()
        logits  = torch.rand(2, 6, 64, 64)
        risk    = torch.sigmoid(torch.rand(2, 1))
        labels  = torch.randint(0, 6, (2, 64, 64))
        risk_gt = torch.rand(2, 1)

        loss, details = loss_fn(logits, risk, labels, risk_gt)
        assert loss.item() > 0
        assert "ce_loss" in details
        assert "risk_loss" in details

    def test_compute_metrics(self):
        import torch
        from ml.pipelines.train import compute_metrics

        logits = torch.zeros(2, 6, 32, 32)
        logits[:, 0, :, :] = 10  # predict class 0 everywhere
        labels = torch.zeros(2, 32, 32, dtype=torch.long)  # all class 0

        metrics = compute_metrics(logits, labels)
        assert metrics["accuracy"] == pytest.approx(1.0, abs=0.01)
        assert "mean_iou" in metrics


# ─────────────────────────────────────────
# CONFTEST / FIXTURES (pytest.ini)
# ─────────────────────────────────────────

# pytest.ini content (create separately):
# [pytest]
# asyncio_mode = auto
# testpaths = tests
