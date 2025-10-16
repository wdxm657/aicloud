"""主应用测试模块."""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock

from src.main import app


class TestMainApp:
    """主应用测试类."""

    def test_root_endpoint(self, test_client):
        """测试根路径端点."""
        response = test_client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "version" in data
        assert "status" in data

    @patch("src.main.yolo_engine")
    @patch("src.main.redis_client")
    def test_health_endpoint(self, mock_redis, mock_yolo, test_client):
        """测试健康检查端点."""
        # 模拟依赖
        mock_redis.get_active_connections.return_value = 5
        mock_redis.get_queue_size.return_value = 0
        
        response = test_client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "timestamp" in data
        assert "gpu_available" in data

    def test_detect_endpoint_invalid_image(self, test_client):
        """测试检测端点 - 无效图像."""
        response = test_client.post(
            "/detect",
            json={
                "image": "invalid_base64_data",
                "confidence_threshold": 0.5,
            }
        )
        assert response.status_code == 400

    def test_detect_endpoint_missing_image(self, test_client):
        """测试检测端点 - 缺少图像."""
        response = test_client.post(
            "/detect",
            json={
                "confidence_threshold": 0.5,
            }
        )
        assert response.status_code == 422

    def test_detect_batch_endpoint_empty_list(self, test_client):
        """测试批量检测端点 - 空列表."""
        response = test_client.post(
            "/detect/batch",
            json={
                "images": [],
                "confidence_threshold": 0.5,
            }
        )
        assert response.status_code == 400

    @patch("src.main.metrics_collector")
    def test_metrics_endpoint(self, mock_metrics, test_client):
        """测试指标端点."""
        mock_metrics.get_all_metrics.return_value = {
            "total_requests": 100,
            "avg_processing_time": 0.125,
        }
        
        response = test_client.get("/metrics")
        assert response.status_code == 200
        data = response.json()
        assert "total_requests" in data
        assert "avg_processing_time" in data
