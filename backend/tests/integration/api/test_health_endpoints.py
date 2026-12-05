"""
Integration tests for health API endpoints
"""

from unittest.mock import patch, AsyncMock
import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient


class TestHealthEndpoints:
    """Test health check API endpoints."""

    def test_health_check(self, test_client: TestClient):
        """Test basic health check endpoint."""
        response = test_client.get("/health/")

        assert response.status_code == 200
        health_data = response.json()

        assert "status" in health_data
        assert "timestamp" in health_data
        assert "service" in health_data
        assert "version" in health_data
        assert "environment" in health_data

        assert health_data["status"] == "healthy"
        assert health_data["service"] == "qr-studio-api"

    @patch("app.api.health._check_dependencies")
    async def test_readiness_check_ready(
        self, mock_check_deps, async_client: AsyncClient
    ):
        """Test readiness check when all dependencies are ready."""
        mock_check_deps.return_value = {"redis": True, "filesystem": True}

        response = await async_client.get("/health/ready")

        assert response.status_code == 200
        readiness_data = response.json()

        assert readiness_data["status"] == "ready"
        assert "timestamp" in readiness_data
        assert readiness_data["checks"] == {
            "service": True,
            "dependencies": True,
            "redis": True,
            "filesystem": True,
        }

    @patch("app.api.health._check_dependencies")
    async def test_readiness_check_not_ready(
        self, mock_check_deps, async_client: AsyncClient
    ):
        """Test readiness check when dependencies are not ready."""
        mock_check_deps.return_value = {"redis": False, "filesystem": True}

        response = await async_client.get("/health/ready")

        assert response.status_code == 503
        checks = response.json()["details"]["checks"]
        assert checks["redis"] is False
        assert checks["dependencies"] is False

    def test_liveness_check(self, test_client: TestClient):
        """Test liveness check endpoint."""
        response = test_client.get("/health/live")

        assert response.status_code == 200
        liveness_data = response.json()

        assert liveness_data["status"] == "alive"
        assert "timestamp" in liveness_data

    @patch("app.api.health.cache_manager.get_stats")
    async def test_cache_stats_success(self, mock_get_stats, async_client: AsyncClient):
        """Test cache stats endpoint when cache is working."""
        mock_stats = {
            "connected": True,
            "used_memory": "1M",
            "keyspace_hits": 100,
            "keyspace_misses": 10,
            "hit_rate": 0.91,
        }
        mock_get_stats.return_value = mock_stats

        response = await async_client.get("/health/cache")

        assert response.status_code == 200
        cache_data = response.json()

        assert "timestamp" in cache_data
        assert "cache" in cache_data
        assert cache_data["cache"] == mock_stats

    @patch("app.api.health.cache_manager.get_stats")
    async def test_cache_stats_error(self, mock_get_stats, async_client: AsyncClient):
        """Test cache stats endpoint when cache has error."""
        mock_get_stats.side_effect = Exception("Redis connection failed")

        response = await async_client.get("/health/cache")

        assert response.status_code == 200  # Still returns 200 but with error info
        cache_data = response.json()

        assert "timestamp" in cache_data
        assert "cache" in cache_data
        assert cache_data["cache"]["connected"] is False
        assert "error" in cache_data["cache"]


class TestHealthDependencyChecks:
    """The dependency checks return plain booleans; failures are logged, not raised."""

    @patch("app.api.health._check_qr_service", return_value=True)
    @patch("app.api.health._check_filesystem", return_value=True)
    @patch("app.api.health._check_redis", return_value=True)
    async def test_all_dependencies_pass(self, _redis, _fs, _qr):
        from app.api.health import _check_dependencies

        assert await _check_dependencies() == {
            "redis": True,
            "filesystem": True,
            "qr_service": True,
        }

    @patch("app.api.health._check_qr_service", return_value=True)
    @patch("app.api.health._check_filesystem", return_value=True)
    @patch("app.api.health._check_redis", return_value=False)
    async def test_one_failing_dependency_is_reported_by_name(self, _redis, _fs, _qr):
        from app.api.health import _check_dependencies

        checks = await _check_dependencies()
        assert checks["redis"] is False
        assert checks["filesystem"] is True

    @patch("redis.asyncio.from_url")
    async def test_redis_check_passes_when_ping_succeeds(self, from_url):
        from app.api.health import _check_redis

        from_url.return_value = AsyncMock()
        assert await _check_redis() is True

    @patch("redis.asyncio.from_url")
    async def test_redis_check_fails_when_ping_fails(self, from_url):
        from app.api.health import _check_redis

        from_url.return_value.ping = AsyncMock(side_effect=Exception("Connection lost"))
        assert await _check_redis() is False

    async def test_filesystem_check_passes_on_a_writable_system(self):
        from app.api.health import _check_filesystem

        assert await _check_filesystem() is True

    @patch("tempfile.NamedTemporaryFile", side_effect=OSError("read-only"))
    async def test_filesystem_check_fails_when_it_cannot_write(self, _tmp):
        from app.api.health import _check_filesystem

        assert await _check_filesystem() is False

    async def test_qr_service_check_passes_with_the_real_service(self):
        from app.api.health import _check_qr_service

        assert await _check_qr_service() is True

    @patch("app.services.qr_generator.qr_service")
    async def test_qr_service_check_fails_when_the_service_raises(self, qr_service):
        from app.api.health import _check_qr_service

        qr_service.get_preset_configs.side_effect = Exception("Service error")
        assert await _check_qr_service() is False
