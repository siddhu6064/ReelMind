"""
Phase 2 integration tests — Health endpoints (6 tests)
"""
import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client():
    from app.main import app
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as c:
        yield c


class TestHealthEndpoints:

    async def test_liveness_returns_200(self, client: AsyncClient):
        response = await client.get("/health")
        assert response.status_code == 200

    async def test_liveness_response_schema(self, client: AsyncClient):
        response = await client.get("/health")
        data = response.json()
        assert data["status"] == "ok"
        assert "environment" in data
        assert "version" in data

    async def test_liveness_no_auth_required(self, client: AsyncClient):
        """Health endpoint must be publicly accessible — no JWT needed."""
        response = await client.get("/health")
        assert response.status_code == 200

    async def test_liveness_is_fast(self, client: AsyncClient):
        """Liveness probe must respond quickly (no DB calls)."""
        import time
        start = time.perf_counter()
        await client.get("/health")
        elapsed_ms = (time.perf_counter() - start) * 1000
        assert elapsed_ms < 200, f"Liveness too slow: {elapsed_ms:.0f}ms"

    async def test_liveness_environment_field(self, client: AsyncClient):
        response = await client.get("/health")
        data = response.json()
        assert data["environment"] in ["development", "test", "staging", "production"]

    async def test_readiness_endpoint_exists(self, client: AsyncClient):
        """Readiness endpoint exists even if services are down in test."""
        response = await client.get("/health/ready")
        assert response.status_code in [200, 503]
        data = response.json()
        assert "status" in data
        assert "services" in data
