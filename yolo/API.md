# YOLO11 高并发云服务器 API 文档

## 📋 概述

YOLO11高并发云服务器提供基于YOLO11模型的图像目标检测API服务，支持单张图像检测和批量图像检测，专为高并发场景设计。

- **Base URL**: `http://localhost:8000`
- **API版本**: v1.0.0
- **认证方式**: 可选API密钥认证
- **数据格式**: JSON
- **字符编码**: UTF-8

## 🔐 认证

### API密钥认证（可选）

如果启用了API密钥认证，需要在请求头中包含API密钥：

```http
X-API-Key: your_api_key_here
```

### 配置API密钥

在环境变量中设置：

```bash
ENABLE_API_KEY_AUTH=true
API_KEYS=key1,key2,key3
```

## 📊 通用响应格式

### 成功响应

```json
{
  "success": true,
  "data": {...},
  "message": "操作成功"
}
```

### 错误响应

```json
{
  "success": false,
  "error": "错误描述",
  "error_code": "ERROR_CODE",
  "details": {...}
}
```

### 分页响应

```json
{
  "success": true,
  "data": [...],
  "pagination": {
    "page": 1,
    "per_page": 20,
    "total": 100,
    "total_pages": 5
  }
}
```

## 🏥 健康检查

### 获取服务健康状态

检查服务运行状态和系统资源使用情况。

```http
GET /health
```

#### 响应示例

```json
{
  "status": "healthy",
  "timestamp": 1703123456.789,
  "gpu_available": true,
  "gpu_memory_used": 2.5,
  "gpu_memory_total": 24.0,
  "active_connections": 15,
  "queue_size": 0,
  "total_requests": 1250,
  "avg_processing_time": 0.125
}
```

#### 响应字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| status | string | 服务状态：healthy/unhealthy |
| timestamp | float | 检查时间戳 |
| gpu_available | boolean | GPU是否可用 |
| gpu_memory_used | float | GPU内存使用量(GB) |
| gpu_memory_total | float | GPU总内存(GB) |
| active_connections | integer | 当前活跃连接数 |
| queue_size | integer | 队列中等待的任务数 |
| total_requests | integer | 总请求数 |
| avg_processing_time | float | 平均处理时间(秒) |

## 🎯 图像检测

### 单张图像检测

对单张图像进行目标检测。

```http
POST /detect
Content-Type: application/json
```

#### 请求参数

```json
{
  "image": "base64_encoded_image_data",
  "confidence_threshold": 0.5,
  "nms_threshold": 0.4,
  "max_detections": 100,
  "return_crops": false,
  "client_id": "optional_client_id"
}
```

#### 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| image | string | 是 | - | Base64编码的图像数据 |
| confidence_threshold | float | 否 | 0.5 | 置信度阈值 (0.0-1.0) |
| nms_threshold | float | 否 | 0.4 | NMS阈值 (0.0-1.0) |
| max_detections | integer | 否 | 100 | 最大检测数量 (1-1000) |
| return_crops | boolean | 否 | false | 是否返回裁剪图像 |
| client_id | string | 否 | null | 客户端ID，用于限流 |

#### 响应示例

```json
{
  "success": true,
  "results": [
    {
      "class_id": 0,
      "class_name": "person",
      "confidence": 0.95,
      "bbox": [100, 150, 300, 400],
      "crop": "base64_cropped_image_data"
    },
    {
      "class_id": 2,
      "class_name": "car",
      "confidence": 0.87,
      "bbox": [200, 100, 500, 300]
    }
  ],
  "processing_time": 0.125,
  "image_id": null,
  "error": null
}
```

#### 检测结果字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| class_id | integer | 类别ID (COCO数据集) |
| class_name | string | 类别名称 |
| confidence | float | 置信度 (0.0-1.0) |
| bbox | array | 边界框坐标 [x1, y1, x2, y2] |
| crop | string | 裁剪图像(Base64，可选) |

### 批量图像检测

对多张图像进行批量目标检测。

```http
POST /detect/batch
Content-Type: application/json
```

#### 请求参数

```json
{
  "images": [
    "base64_encoded_image_1",
    "base64_encoded_image_2",
    "base64_encoded_image_3"
  ],
  "confidence_threshold": 0.5,
  "nms_threshold": 0.4,
  "max_detections": 100,
  "client_id": "optional_client_id"
}
```

#### 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| images | array | 是 | - | Base64编码的图像数据列表 |
| confidence_threshold | float | 否 | 0.5 | 置信度阈值 (0.0-1.0) |
| nms_threshold | float | 否 | 0.4 | NMS阈值 (0.0-1.0) |
| max_detections | integer | 否 | 100 | 最大检测数量 (1-1000) |
| client_id | string | 否 | null | 客户端ID，用于限流 |

#### 响应示例

```json
[
  {
    "success": true,
    "results": [
      {
        "class_id": 0,
        "class_name": "person",
        "confidence": 0.95,
        "bbox": [100, 150, 300, 400]
      }
    ],
    "processing_time": 0.0,
    "image_id": "0",
    "error": null
  },
  {
    "success": true,
    "results": [
      {
        "class_id": 2,
        "class_name": "car",
        "confidence": 0.87,
        "bbox": [200, 100, 500, 300]
      }
    ],
    "processing_time": 0.0,
    "image_id": "1",
    "error": null
  }
]
```

## 📈 性能指标

### 获取服务指标

获取详细的性能指标和统计信息。

```http
GET /metrics
```

#### 响应示例

```json
{
  "timestamp": 1703123456.789,
  "total_requests": 1250,
  "avg_processing_time": 0.125,
  "p95_processing_time": 0.200,
  "p99_processing_time": 0.350,
  "success_rate": 0.98,
  "endpoint_metrics": {
    "detect": {
      "success_count": 1000,
      "error_count": 20,
      "total_count": 1020,
      "success_rate": 0.98
    },
    "detect_batch": {
      "success_count": 200,
      "error_count": 5,
      "total_count": 205,
      "success_rate": 0.976
    }
  },
  "batch_metrics": {
    "total_batch_requests": 200,
    "total_processed_images": 800,
    "avg_batch_size": 4.0
  },
  "memory_metrics": {
    "request_times_cache_size": 1000,
    "success_counts_size": 2,
    "error_counts_size": 2
  }
}
```

#### 指标字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| timestamp | float | 指标收集时间戳 |
| total_requests | integer | 总请求数 |
| avg_processing_time | float | 平均处理时间(秒) |
| p95_processing_time | float | P95处理时间(秒) |
| p99_processing_time | float | P99处理时间(秒) |
| success_rate | float | 成功率 |
| endpoint_metrics | object | 各端点指标 |
| batch_metrics | object | 批量处理指标 |
| memory_metrics | object | 内存使用指标 |

## 🏠 根路径

### 获取服务信息

获取服务基本信息和版本。

```http
GET /
```

#### 响应示例

```json
{
  "message": "YOLO11 高并发检测服务",
  "version": "1.0.0",
  "status": "running"
}
```

## 📚 API文档

### 交互式API文档

访问Swagger UI交互式文档：

```http
GET /docs
```

### ReDoc文档

访问ReDoc格式文档：

```http
GET /redoc
```

## 🚨 错误码

### HTTP状态码

| 状态码 | 说明 |
|--------|------|
| 200 | 请求成功 |
| 400 | 请求参数错误 |
| 401 | 认证失败 |
| 403 | 权限不足 |
| 404 | 资源不存在 |
| 429 | 请求频率过高 |
| 500 | 服务器内部错误 |
| 503 | 服务不可用 |

### 业务错误码

| 错误码 | 说明 |
|--------|------|
| INVALID_IMAGE | 图像格式无效 |
| IMAGE_TOO_LARGE | 图像尺寸过大 |
| BATCH_SIZE_EXCEEDED | 批量大小超限 |
| MODEL_LOAD_ERROR | 模型加载失败 |
| GPU_MEMORY_ERROR | GPU内存不足 |
| RATE_LIMIT_EXCEEDED | 请求频率超限 |

## 📝 使用示例

### Python示例

```python
import requests
import base64
import json

# 读取图像文件
with open('image.jpg', 'rb') as f:
    image_data = base64.b64encode(f.read()).decode('utf-8')

# 单张图像检测
response = requests.post(
    'http://localhost:8000/detect',
    json={
        'image': image_data,
        'confidence_threshold': 0.5,
        'nms_threshold': 0.4,
        'max_detections': 100
    }
)

result = response.json()
print(f"检测到 {len(result['results'])} 个目标")

# 批量图像检测
images = [image_data, image_data]  # 使用同一张图像作为示例
response = requests.post(
    'http://localhost:8000/detect/batch',
    json={
        'images': images,
        'confidence_threshold': 0.5
    }
)

results = response.json()
for i, result in enumerate(results):
    print(f"图像 {i}: 检测到 {len(result['results'])} 个目标")
```

### JavaScript示例

```javascript
// 单张图像检测
async function detectImage(imageFile) {
    const formData = new FormData();
    formData.append('image', imageFile);
    
    const response = await fetch('http://localhost:8000/detect', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            image: await fileToBase64(imageFile),
            confidence_threshold: 0.5,
            nms_threshold: 0.4,
            max_detections: 100
        })
    });
    
    const result = await response.json();
    return result;
}

// 文件转Base64
function fileToBase64(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.readAsDataURL(file);
        reader.onload = () => resolve(reader.result.split(',')[1]);
        reader.onerror = error => reject(error);
    });
}
```

### cURL示例

```bash
# 健康检查
curl -X GET http://localhost:8000/health

# 单张图像检测
curl -X POST http://localhost:8000/detect \
  -H "Content-Type: application/json" \
  -d '{
    "image": "base64_encoded_image_data",
    "confidence_threshold": 0.5,
    "nms_threshold": 0.4,
    "max_detections": 100
  }'

# 批量图像检测
curl -X POST http://localhost:8000/detect/batch \
  -H "Content-Type: application/json" \
  -d '{
    "images": ["base64_image_1", "base64_image_2"],
    "confidence_threshold": 0.5
  }'

# 获取指标
curl -X GET http://localhost:8000/metrics
```

## 🔧 配置说明

### 环境变量

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| HOST | 0.0.0.0 | 服务器主机地址 |
| PORT | 8000 | 服务器端口 |
| YOLO_MODEL_PATH | yolo11n.pt | YOLO模型文件路径 |
| DEVICE | cuda | 推理设备 |
| BATCH_SIZE | 8 | 批量处理大小 |
| MAX_WORKERS | 4 | 最大工作线程数 |
| RATE_LIMIT_PER_MINUTE | 100 | 每分钟请求限制 |
| RATE_LIMIT_BURST | 200 | 突发请求限制 |
| MAX_IMAGE_SIZE | 10485760 | 最大图像大小(字节) |
| MAX_BATCH_SIZE | 32 | 最大批量大小 |
| REQUEST_TIMEOUT | 30 | 请求超时时间(秒) |

### 支持的图像格式

- JPEG (.jpg, .jpeg)
- PNG (.png)
- BMP (.bmp)
- TIFF (.tiff)

### 支持的YOLO模型

| 模型 | 大小 | 速度 | 精度 | 推荐场景 |
|------|------|------|------|----------|
| yolo11n.pt | 6MB | 最快 | 较低 | 实时检测 |
| yolo11s.pt | 22MB | 快 | 中等 | 平衡性能 |
| yolo11m.pt | 50MB | 中等 | 较高 | 高精度需求 |
| yolo11l.pt | 87MB | 慢 | 高 | 离线处理 |
| yolo11x.pt | 136MB | 最慢 | 最高 | 最高精度 |

## 📊 性能基准

### 测试环境
- **GPU**: Nvidia RTX 4090
- **CPU**: 16核心
- **内存**: 64GB
- **模型**: YOLO11n

### 性能指标
- **单张图像**: ~50ms
- **批量处理**: ~30ms/张 (批量大小8)
- **并发处理**: 100+ QPS
- **GPU利用率**: 80-90%
- **内存使用**: 8-12GB

## 🛠️ 故障排除

### 常见问题

#### 1. 图像解码失败
```
错误: 图像解码失败
解决: 检查图像格式和Base64编码是否正确
```

#### 2. GPU内存不足
```
错误: GPU内存不足
解决: 减少批量大小或使用更小的模型
```

#### 3. 请求超时
```
错误: 请求超时
解决: 增加REQUEST_TIMEOUT或减少图像尺寸
```

#### 4. 限流错误
```
错误: 请求频率过高
解决: 降低请求频率或增加限流阈值
```

## 📞 技术支持

- **文档**: [项目Wiki](wiki-url)
- **问题报告**: [GitHub Issues](issues-url)
- **讨论**: [GitHub Discussions](discussions-url)

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。
