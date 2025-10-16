"""测试配置文件.

提供测试用的fixtures和配置。
"""

import asyncio
import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock

from src.main import app
from src.config.settings import Settings


@pytest.fixture(scope="session")
def event_loop():
    """创建事件循环."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def test_client():
    """创建测试客户端."""
    return TestClient(app)


@pytest.fixture
def test_settings():
    """创建测试配置."""
    return Settings(
        HOST="127.0.0.1",
        PORT=8001,
        ENVIRONMENT="testing",
        DEBUG=True,
        YOLO_MODEL_PATH="test_model.pt",
        DEVICE="cpu",
        BATCH_SIZE=2,
        MAX_WORKERS=2,
    )


@pytest.fixture
def mock_redis_client():
    """创建模拟Redis客户端."""
    mock_client = AsyncMock()
    mock_client.ping.return_value = True
    mock_client.get.return_value = None
    mock_client.set.return_value = True
    mock_client.delete.return_value = 1
    mock_client.exists.return_value = 0
    return mock_client


@pytest.fixture
def mock_yolo_engine():
    """创建模拟YOLO推理引擎."""
    mock_engine = AsyncMock()
    mock_engine.detect_single.return_value = [
        {
            "class_id": 0,
            "class_name": "person",
            "confidence": 0.95,
            "bbox": [100, 150, 300, 400],
        }
    ]
    mock_engine.detect_batch.return_value = [
        [
            {
                "class_id": 0,
                "class_name": "person",
                "confidence": 0.95,
                "bbox": [100, 150, 300, 400],
            }
        ]
    ]
    return mock_engine


@pytest.fixture
def sample_image_base64():
    """创建示例Base64图像数据."""
    import base64
    import io
    from PIL import Image
    import numpy as np

    # 创建一个简单的测试图像
    image = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
    pil_image = Image.fromarray(image)
    
    # 转换为Base64
    buffer = io.BytesIO()
    pil_image.save(buffer, format="JPEG")
    image_data = buffer.getvalue()
    
    return base64.b64encode(image_data).decode("utf-8")


@pytest.fixture
def mock_rate_limiter():
    """创建模拟限流器."""
    mock_limiter = AsyncMock()
    mock_limiter.check_rate_limit.return_value = True
    return mock_limiter


@pytest.fixture
def mock_metrics_collector():
    """创建模拟指标收集器."""
    mock_metrics = AsyncMock()
    mock_metrics.record_request.return_value = None
    mock_metrics.record_batch_request.return_value = None
    mock_metrics.get_total_requests.return_value = 100
    mock_metrics.get_avg_processing_time.return_value = 0.125
    return mock_metrics
