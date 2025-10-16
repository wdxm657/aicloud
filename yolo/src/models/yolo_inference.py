"""
YOLO11 推理引擎
支持高并发、批量处理和GPU加速
"""

import asyncio
import logging
import time
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
import torch
import cv2
from ultralytics import YOLO
from concurrent.futures import ThreadPoolExecutor
import threading
from queue import Queue, Empty
import gc

logger = logging.getLogger(__name__)

class YOLOInferenceEngine:
    """YOLO11推理引擎"""
    
    def __init__(
        self,
        model_path: str,
        device: str = "cuda",
        batch_size: int = 8,
        max_workers: int = 4,
        confidence_threshold: float = 0.5,
        nms_threshold: float = 0.4
    ):
        self.model_path = model_path
        self.device = device if torch.cuda.is_available() else "cpu"
        self.batch_size = batch_size
        self.max_workers = max_workers
        self.confidence_threshold = confidence_threshold
        self.nms_threshold = nms_threshold
        
        self.model: Optional[YOLO] = None
        self.thread_pool: Optional[ThreadPoolExecutor] = None
        self.batch_queue: Queue = Queue(maxsize=100)
        self.result_cache: Dict[str, Any] = {}
        self.cache_lock = threading.Lock()
        
        # 性能统计
        self.total_inferences = 0
        self.total_processing_time = 0.0
        self.stats_lock = threading.Lock()
        
        # COCO类别名称
        self.class_names = [
            'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus', 'train', 'truck', 'boat',
            'traffic light', 'fire hydrant', 'stop sign', 'parking meter', 'bench', 'bird', 'cat',
            'dog', 'horse', 'sheep', 'cow', 'elephant', 'bear', 'zebra', 'giraffe', 'backpack',
            'umbrella', 'handbag', 'tie', 'suitcase', 'frisbee', 'skis', 'snowboard', 'sports ball',
            'kite', 'baseball bat', 'baseball glove', 'skateboard', 'surfboard', 'tennis racket',
            'bottle', 'wine glass', 'cup', 'fork', 'knife', 'spoon', 'bowl', 'banana', 'apple',
            'sandwich', 'orange', 'broccoli', 'carrot', 'hot dog', 'pizza', 'donut', 'cake',
            'chair', 'couch', 'potted plant', 'bed', 'dining table', 'toilet', 'tv', 'laptop',
            'mouse', 'remote', 'keyboard', 'cell phone', 'microwave', 'oven', 'toaster', 'sink',
            'refrigerator', 'book', 'clock', 'vase', 'scissors', 'teddy bear', 'hair drier', 'toothbrush'
        ]
    
    async def initialize(self):
        """初始化模型和线程池"""
        logger.info(f"正在初始化YOLO11推理引擎，设备: {self.device}")
        
        # 在线程池中加载模型
        loop = asyncio.get_event_loop()
        self.model = await loop.run_in_executor(
            None, self._load_model
        )
        
        # 初始化线程池
        self.thread_pool = ThreadPoolExecutor(max_workers=self.max_workers)
        
        # 预热模型
        await self._warmup_model()
        
        logger.info("YOLO11推理引擎初始化完成")
    
    def _load_model(self) -> YOLO:
        """加载YOLO模型"""
        try:
            model = YOLO(self.model_path)
            model.to(self.device)
            
            # 设置推理参数
            model.overrides['conf'] = self.confidence_threshold
            model.overrides['iou'] = self.nms_threshold
            model.overrides['max_det'] = 1000
            
            logger.info(f"YOLO模型加载成功: {self.model_path}")
            return model
        except Exception as e:
            logger.error(f"模型加载失败: {e}")
            raise
    
    async def _warmup_model(self):
        """预热模型"""
        logger.info("正在预热模型...")
        
        # 创建虚拟输入
        dummy_image = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
        
        # 预热推理
        for _ in range(3):
            await self._inference_single(dummy_image)
        
        logger.info("模型预热完成")
    
    async def detect_single(
        self,
        image: np.ndarray,
        confidence_threshold: Optional[float] = None,
        nms_threshold: Optional[float] = None,
        max_detections: int = 100,
        return_crops: bool = False
    ) -> List[Dict[str, Any]]:
        """单张图像检测"""
        start_time = time.time()
        
        try:
            # 执行推理
            results = await self._inference_single(
                image,
                confidence_threshold or self.confidence_threshold,
                nms_threshold or self.nms_threshold
            )
            
            # 解析结果
            detections = self._parse_results(
                results, image, max_detections, return_crops
            )
            
            # 更新统计
            processing_time = time.time() - start_time
            self._update_stats(processing_time)
            
            return detections
            
        except Exception as e:
            logger.error(f"单张图像检测失败: {e}")
            raise
    
    async def detect_batch(
        self,
        images: List[np.ndarray],
        confidence_threshold: Optional[float] = None,
        nms_threshold: Optional[float] = None,
        max_detections: int = 100
    ) -> List[List[Dict[str, Any]]]:
        """批量图像检测"""
        start_time = time.time()
        
        try:
            # 分批处理
            batch_results = []
            for i in range(0, len(images), self.batch_size):
                batch = images[i:i + self.batch_size]
                
                # 执行批量推理
                results = await self._inference_batch(
                    batch,
                    confidence_threshold or self.confidence_threshold,
                    nms_threshold or self.nms_threshold
                )
                
                # 解析每张图像的结果
                for j, result in enumerate(results):
                    detections = self._parse_results(
                        result, batch[j], max_detections, False
                    )
                    batch_results.append(detections)
            
            # 更新统计
            processing_time = time.time() - start_time
            self._update_stats(processing_time, len(images))
            
            return batch_results
            
        except Exception as e:
            logger.error(f"批量检测失败: {e}")
            raise
    
    async def _inference_single(
        self,
        image: np.ndarray,
        confidence_threshold: float,
        nms_threshold: float
    ) -> Any:
        """单张图像推理"""
        loop = asyncio.get_event_loop()
        
        return await loop.run_in_executor(
            self.thread_pool,
            self._run_inference,
            image,
            confidence_threshold,
            nms_threshold
        )
    
    async def _inference_batch(
        self,
        images: List[np.ndarray],
        confidence_threshold: float,
        nms_threshold: float
    ) -> List[Any]:
        """批量图像推理"""
        loop = asyncio.get_event_loop()
        
        return await loop.run_in_executor(
            self.thread_pool,
            self._run_batch_inference,
            images,
            confidence_threshold,
            nms_threshold
        )
    
    def _run_inference(
        self,
        image: np.ndarray,
        confidence_threshold: float,
        nms_threshold: float
    ) -> Any:
        """在线程池中运行推理"""
        try:
            # 设置推理参数
            self.model.overrides['conf'] = confidence_threshold
            self.model.overrides['iou'] = nms_threshold
            
            # 执行推理
            results = self.model(image, verbose=False)
            
            return results[0] if results else None
            
        except Exception as e:
            logger.error(f"推理执行失败: {e}")
            raise
    
    def _run_batch_inference(
        self,
        images: List[np.ndarray],
        confidence_threshold: float,
        nms_threshold: float
    ) -> List[Any]:
        """在线程池中运行批量推理"""
        try:
            # 设置推理参数
            self.model.overrides['conf'] = confidence_threshold
            self.model.overrides['iou'] = nms_threshold
            
            # 执行批量推理
            results = self.model(images, verbose=False)
            
            return results if results else []
            
        except Exception as e:
            logger.error(f"批量推理执行失败: {e}")
            raise
    
    def _parse_results(
        self,
        result: Any,
        image: np.ndarray,
        max_detections: int,
        return_crops: bool
    ) -> List[Dict[str, Any]]:
        """解析检测结果"""
        detections = []
        
        if result is None or not hasattr(result, 'boxes'):
            return detections
        
        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            return detections
        
        # 获取检测框、置信度和类别
        xyxy = boxes.xyxy.cpu().numpy()  # 边界框坐标
        conf = boxes.conf.cpu().numpy()  # 置信度
        cls = boxes.cls.cpu().numpy().astype(int)  # 类别ID
        
        # 限制检测数量
        if len(xyxy) > max_detections:
            # 按置信度排序并取前max_detections个
            sorted_indices = np.argsort(conf)[::-1][:max_detections]
            xyxy = xyxy[sorted_indices]
            conf = conf[sorted_indices]
            cls = cls[sorted_indices]
        
        # 构建检测结果
        for i in range(len(xyxy)):
            x1, y1, x2, y2 = xyxy[i]
            confidence = float(conf[i])
            class_id = int(cls[i])
            class_name = self.class_names[class_id] if class_id < len(self.class_names) else f"class_{class_id}"
            
            detection = {
                'class_id': class_id,
                'class_name': class_name,
                'confidence': confidence,
                'bbox': [float(x1), float(y1), float(x2), float(y2)]
            }
            
            # 如果需要返回裁剪图像
            if return_crops:
                try:
                    # 确保坐标在图像范围内
                    h, w = image.shape[:2]
                    x1 = max(0, int(x1))
                    y1 = max(0, int(y1))
                    x2 = min(w, int(x2))
                    y2 = min(h, int(y2))
                    
                    if x2 > x1 and y2 > y1:
                        crop = image[y1:y2, x1:x2]
                        detection['crop'] = crop
                except Exception as e:
                    logger.warning(f"裁剪图像失败: {e}")
            
            detections.append(detection)
        
        return detections
    
    def _update_stats(self, processing_time: float, num_images: int = 1):
        """更新性能统计"""
        with self.stats_lock:
            self.total_inferences += num_images
            self.total_processing_time += processing_time
    
    def get_stats(self) -> Dict[str, Any]:
        """获取性能统计"""
        with self.stats_lock:
            avg_time = (
                self.total_processing_time / self.total_inferences
                if self.total_inferences > 0 else 0.0
            )
            
            return {
                'total_inferences': self.total_inferences,
                'total_processing_time': self.total_processing_time,
                'avg_processing_time': avg_time,
                'device': self.device,
                'batch_size': self.batch_size,
                'max_workers': self.max_workers
            }
    
    async def cleanup(self):
        """清理资源"""
        logger.info("正在清理YOLO推理引擎...")
        
        if self.thread_pool:
            self.thread_pool.shutdown(wait=True)
        
        if self.model:
            del self.model
            self.model = None
        
        # 清理GPU内存
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            gc.collect()
        
        logger.info("YOLO推理引擎清理完成")
