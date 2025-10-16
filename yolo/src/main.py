"""YOLO11 高并发云服务器主程序.

支持高并发图像检测，基于FastAPI + Redis + 异步处理。
遵循阿里云和Google代码规范。
"""

import asyncio
import base64
import io
import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
import redis.asyncio as redis
import torch
import uvicorn
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from PIL import Image
from pydantic import BaseModel, Field

from config.settings import Settings
from models.yolo_inference import YOLOInferenceEngine
from utils.metrics import MetricsCollector
from utils.rate_limiter import RateLimiter
from utils.redis_client import RedisClient

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# 全局变量
yolo_engine: Optional[YOLOInferenceEngine] = None
redis_client: Optional[RedisClient] = None
rate_limiter: Optional[RateLimiter] = None
metrics_collector: Optional[MetricsCollector] = None
settings = Settings()

# 线程池用于CPU密集型任务
thread_pool = ThreadPoolExecutor(max_workers=settings.MAX_WORKERS)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global yolo_engine, redis_client, rate_limiter, metrics_collector
    
    logger.info("正在启动YOLO11高并发服务器...")
    
    # 初始化Redis连接
    redis_client = RedisClient()
    await redis_client.connect()
    
    # 初始化限流器
    rate_limiter = RateLimiter(redis_client)
    
    # 初始化指标收集器
    metrics_collector = MetricsCollector(redis_client)
    
    # 初始化YOLO推理引擎
    yolo_engine = YOLOInferenceEngine(
        model_path=settings.YOLO_MODEL_PATH,
        device=settings.DEVICE,
        batch_size=settings.BATCH_SIZE,
        max_workers=settings.MAX_WORKERS
    )
    await yolo_engine.initialize()
    
    logger.info("YOLO11服务器启动完成")
    
    yield
    
    # 清理资源
    logger.info("正在关闭YOLO11服务器...")
    if yolo_engine:
        await yolo_engine.cleanup()
    if redis_client:
        await redis_client.disconnect()
    thread_pool.shutdown(wait=True)
    logger.info("服务器已关闭")

# 创建FastAPI应用
app = FastAPI(
    title="YOLO11 高并发检测服务",
    description="基于YOLO11的高性能图像检测API服务",
    version="1.0.0",
    lifespan=lifespan
)

# 添加中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)

# 请求模型
class DetectionRequest(BaseModel):
    image: str = Field(..., description="Base64编码的图像数据")
    confidence_threshold: float = Field(0.5, ge=0.0, le=1.0, description="置信度阈值")
    nms_threshold: float = Field(0.4, ge=0.0, le=1.0, description="NMS阈值")
    max_detections: int = Field(100, ge=1, le=1000, description="最大检测数量")
    return_crops: bool = Field(False, description="是否返回裁剪图像")
    client_id: Optional[str] = Field(None, description="客户端ID")

class BatchDetectionRequest(BaseModel):
    images: List[str] = Field(..., description="Base64编码的图像数据列表")
    confidence_threshold: float = Field(0.5, ge=0.0, le=1.0, description="置信度阈值")
    nms_threshold: float = Field(0.4, ge=0.0, le=1.0, description="NMS阈值")
    max_detections: int = Field(100, ge=1, le=1000, description="最大检测数量")
    client_id: Optional[str] = Field(None, description="客户端ID")

# 响应模型
class DetectionResult(BaseModel):
    class_id: int
    class_name: str
    confidence: float
    bbox: List[float]  # [x1, y1, x2, y2]
    crop: Optional[str] = None  # Base64编码的裁剪图像

class DetectionResponse(BaseModel):
    success: bool
    results: List[DetectionResult]
    processing_time: float
    image_id: Optional[str] = None
    error: Optional[str] = None

class HealthResponse(BaseModel):
    status: str
    timestamp: float
    gpu_available: bool
    gpu_memory_used: float
    gpu_memory_total: float
    active_connections: int
    queue_size: int
    total_requests: int
    avg_processing_time: float

# 依赖注入
async def get_redis_client() -> RedisClient:
    return redis_client

async def get_rate_limiter() -> RateLimiter:
    return rate_limiter

async def get_metrics_collector() -> MetricsCollector:
    return metrics_collector

# 工具函数
def decode_base64_image(image_str: str) -> np.ndarray:
    """解码Base64图像"""
    try:
        # 移除data:image前缀
        if ',' in image_str:
            image_str = image_str.split(',')[1]
        
        image_data = base64.b64decode(image_str)
        image = Image.open(io.BytesIO(image_data))
        
        # 转换为RGB格式
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        # 转换为numpy数组
        return np.array(image)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"图像解码失败: {str(e)}")

def encode_base64_image(image: np.ndarray) -> str:
    """编码图像为Base64"""
    try:
        # 转换为PIL图像
        if image.dtype != np.uint8:
            image = (image * 255).astype(np.uint8)
        
        pil_image = Image.fromarray(image)
        buffer = io.BytesIO()
        pil_image.save(buffer, format='JPEG', quality=85)
        image_data = buffer.getvalue()
        
        return base64.b64encode(image_data).decode('utf-8')
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"图像编码失败: {str(e)}")

# API路由
@app.get("/", response_model=Dict[str, str])
async def root():
    """根路径"""
    return {
        "message": "YOLO11 高并发检测服务",
        "version": "1.0.0",
        "status": "running"
    }

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查"""
    try:
        gpu_available = torch.cuda.is_available()
        gpu_memory_used = 0.0
        gpu_memory_total = 0.0
        
        if gpu_available:
            gpu_memory_used = torch.cuda.memory_allocated() / 1024**3  # GB
            gpu_memory_total = torch.cuda.memory_reserved() / 1024**3  # GB
        
        # 获取Redis统计信息
        active_connections = await redis_client.get_active_connections()
        queue_size = await redis_client.get_queue_size()
        
        # 获取指标
        total_requests = await metrics_collector.get_total_requests()
        avg_processing_time = await metrics_collector.get_avg_processing_time()
        
        return HealthResponse(
            status="healthy",
            timestamp=time.time(),
            gpu_available=gpu_available,
            gpu_memory_used=gpu_memory_used,
            gpu_memory_total=gpu_memory_total,
            active_connections=active_connections,
            queue_size=queue_size,
            total_requests=total_requests,
            avg_processing_time=avg_processing_time
        )
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        raise HTTPException(status_code=500, detail="健康检查失败")

@app.post("/detect", response_model=DetectionResponse)
async def detect_objects(
    request: DetectionRequest,
    background_tasks: BackgroundTasks,
    rate_limiter: RateLimiter = Depends(get_rate_limiter),
    metrics: MetricsCollector = Depends(get_metrics_collector)
):
    """单张图像目标检测"""
    start_time = time.time()
    
    try:
        # 限流检查
        if request.client_id:
            if not await rate_limiter.check_rate_limit(request.client_id):
                raise HTTPException(status_code=429, detail="请求频率过高")
        
        # 解码图像
        image = decode_base64_image(request.image)
        
        # 执行检测
        results = await yolo_engine.detect_single(
            image=image,
            confidence_threshold=request.confidence_threshold,
            nms_threshold=request.nms_threshold,
            max_detections=request.max_detections,
            return_crops=request.return_crops
        )
        
        # 构建响应
        detection_results = []
        for result in results:
            detection_result = DetectionResult(
                class_id=result['class_id'],
                class_name=result['class_name'],
                confidence=result['confidence'],
                bbox=result['bbox']
            )
            
            if request.return_crops and 'crop' in result:
                detection_result.crop = encode_base64_image(result['crop'])
            
            detection_results.append(detection_result)
        
        processing_time = time.time() - start_time
        
        # 记录指标
        background_tasks.add_task(
            metrics.record_request,
            processing_time=processing_time,
            success=True
        )
        
        return DetectionResponse(
            success=True,
            results=detection_results,
            processing_time=processing_time
        )
        
    except HTTPException:
        raise
    except Exception as e:
        processing_time = time.time() - start_time
        logger.error(f"检测失败: {e}")
        
        # 记录错误指标
        background_tasks.add_task(
            metrics.record_request,
            processing_time=processing_time,
            success=False
        )
        
        return DetectionResponse(
            success=False,
            results=[],
            processing_time=processing_time,
            error=str(e)
        )

@app.post("/detect/batch", response_model=List[DetectionResponse])
async def detect_objects_batch(
    request: BatchDetectionRequest,
    background_tasks: BackgroundTasks,
    rate_limiter: RateLimiter = Depends(get_rate_limiter),
    metrics: MetricsCollector = Depends(get_metrics_collector)
):
    """批量图像目标检测"""
    start_time = time.time()
    
    try:
        # 限流检查
        if request.client_id:
            if not await rate_limiter.check_rate_limit(request.client_id, len(request.images)):
                raise HTTPException(status_code=429, detail="请求频率过高")
        
        # 解码所有图像
        images = []
        for i, image_str in enumerate(request.images):
            try:
                image = decode_base64_image(image_str)
                images.append(image)
            except Exception as e:
                logger.error(f"图像 {i} 解码失败: {e}")
                continue
        
        if not images:
            raise HTTPException(status_code=400, detail="没有有效的图像")
        
        # 批量检测
        batch_results = await yolo_engine.detect_batch(
            images=images,
            confidence_threshold=request.confidence_threshold,
            nms_threshold=request.nms_threshold,
            max_detections=request.max_detections
        )
        
        # 构建响应
        responses = []
        for i, results in enumerate(batch_results):
            detection_results = []
            for result in results:
                detection_result = DetectionResult(
                    class_id=result['class_id'],
                    class_name=result['class_name'],
                    confidence=result['confidence'],
                    bbox=result['bbox']
                )
                detection_results.append(detection_result)
            
            responses.append(DetectionResponse(
                success=True,
                results=detection_results,
                processing_time=0.0,  # 批量处理时间在总体中计算
                image_id=str(i)
            ))
        
        processing_time = time.time() - start_time
        
        # 记录指标
        background_tasks.add_task(
            metrics.record_batch_request,
            batch_size=len(images),
            processing_time=processing_time,
            success=True
        )
        
        return responses
        
    except HTTPException:
        raise
    except Exception as e:
        processing_time = time.time() - start_time
        logger.error(f"批量检测失败: {e}")
        
        # 记录错误指标
        background_tasks.add_task(
            metrics.record_batch_request,
            batch_size=len(request.images),
            processing_time=processing_time,
            success=False
        )
        
        raise HTTPException(status_code=500, detail=f"批量检测失败: {str(e)}")

@app.get("/metrics")
async def get_metrics(metrics: MetricsCollector = Depends(get_metrics_collector)):
    """获取服务指标"""
    try:
        return await metrics.get_all_metrics()
    except Exception as e:
        logger.error(f"获取指标失败: {e}")
        raise HTTPException(status_code=500, detail="获取指标失败")

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        workers=1,  # 使用单进程，通过异步处理并发
        loop="asyncio",
        log_level="info",
        access_log=True
    )
