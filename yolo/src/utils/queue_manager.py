"""
请求队列管理器
支持优先级队列、批量处理和任务调度
"""

import asyncio
import logging
import time
import uuid
from typing import Any, Dict, List, Optional, Callable, Union
from dataclasses import dataclass, asdict
from enum import Enum
import json
from .redis_client import RedisClient

logger = logging.getLogger(__name__)

class TaskPriority(Enum):
    """任务优先级"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4

class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

@dataclass
class Task:
    """任务对象"""
    id: str
    task_type: str
    data: Dict[str, Any]
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.PENDING
    created_at: float = 0.0
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    retry_count: int = 0
    max_retries: int = 3
    timeout: int = 300
    result: Optional[Any] = None
    error: Optional[str] = None
    client_id: Optional[str] = None
    
    def __post_init__(self):
        if self.created_at == 0.0:
            self.created_at = time.time()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        data['priority'] = self.priority.value
        data['status'] = self.status.value
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Task':
        """从字典创建任务"""
        data['priority'] = TaskPriority(data['priority'])
        data['status'] = TaskStatus(data['status'])
        return cls(**data)

class QueueManager:
    """队列管理器"""
    
    def __init__(
        self,
        redis_client: RedisClient,
        max_workers: int = 4,
        queue_name: str = "default",
        batch_size: int = 8,
        batch_timeout: float = 1.0
    ):
        self.redis = redis_client
        self.max_workers = max_workers
        self.queue_name = queue_name
        self.batch_size = batch_size
        self.batch_timeout = batch_timeout
        
        # 任务处理器
        self.task_handlers: Dict[str, Callable] = {}
        
        # 工作线程
        self.workers: List[asyncio.Task] = []
        self.is_running = False
        
        # 批量处理队列
        self.batch_queue: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self.batch_processor_task: Optional[asyncio.Task] = None
        
        # 统计信息
        self.total_tasks = 0
        self.completed_tasks = 0
        self.failed_tasks = 0
        self.start_time = time.time()
    
    def register_handler(self, task_type: str, handler: Callable):
        """注册任务处理器"""
        self.task_handlers[task_type] = handler
        logger.info(f"注册任务处理器: {task_type}")
    
    async def start(self):
        """启动队列管理器"""
        if self.is_running:
            return
        
        self.is_running = True
        
        # 启动工作线程
        for i in range(self.max_workers):
            worker = asyncio.create_task(self._worker(f"worker-{i}"))
            self.workers.append(worker)
        
        # 启动批量处理器
        self.batch_processor_task = asyncio.create_task(self._batch_processor())
        
        logger.info(f"队列管理器已启动，工作线程数: {self.max_workers}")
    
    async def stop(self):
        """停止队列管理器"""
        self.is_running = False
        
        # 停止工作线程
        for worker in self.workers:
            worker.cancel()
        
        if self.workers:
            await asyncio.gather(*self.workers, return_exceptions=True)
        
        # 停止批量处理器
        if self.batch_processor_task:
            self.batch_processor_task.cancel()
            try:
                await self.batch_processor_task
            except asyncio.CancelledError:
                pass
        
        logger.info("队列管理器已停止")
    
    async def enqueue(
        self,
        task_type: str,
        data: Dict[str, Any],
        priority: TaskPriority = TaskPriority.NORMAL,
        client_id: Optional[str] = None,
        timeout: int = 300,
        max_retries: int = 3
    ) -> str:
        """添加任务到队列"""
        task_id = str(uuid.uuid4())
        task = Task(
            id=task_id,
            task_type=task_type,
            data=data,
            priority=priority,
            client_id=client_id,
            timeout=timeout,
            max_retries=max_retries
        )
        
        # 存储任务到Redis
        await self.redis.set_cache(
            f"task:{task_id}",
            task.to_dict(),
            ttl=timeout + 3600  # 任务过期时间 + 1小时缓冲
        )
        
        # 添加到优先级队列
        score = self._calculate_score(task)
        await self.redis.redis.zadd(
            f"queue:{self.queue_name}",
            {task_id: score}
        )
        
        self.total_tasks += 1
        logger.info(f"任务已入队: {task_id}, 类型: {task_type}, 优先级: {priority.name}")
        
        return task_id
    
    async def enqueue_batch(
        self,
        task_type: str,
        batch_data: List[Dict[str, Any]],
        priority: TaskPriority = TaskPriority.NORMAL,
        client_id: Optional[str] = None
    ) -> List[str]:
        """批量添加任务"""
        task_ids = []
        
        for data in batch_data:
            task_id = await self.enqueue(
                task_type=task_type,
                data=data,
                priority=priority,
                client_id=client_id
            )
            task_ids.append(task_id)
        
        logger.info(f"批量任务已入队: {len(task_ids)} 个任务")
        return task_ids
    
    async def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态"""
        task_data = await self.redis.get_cache(f"task:{task_id}")
        if task_data:
            return task_data
        return None
    
    async def cancel_task(self, task_id: str) -> bool:
        """取消任务"""
        task_data = await self.redis.get_cache(f"task:{task_id}")
        if not task_data:
            return False
        
        task = Task.from_dict(task_data)
        
        if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            return False
        
        # 更新任务状态
        task.status = TaskStatus.CANCELLED
        task.completed_at = time.time()
        
        await self.redis.set_cache(f"task:{task_id}", task.to_dict())
        
        # 从队列中移除
        await self.redis.redis.zrem(f"queue:{self.queue_name}", task_id)
        
        logger.info(f"任务已取消: {task_id}")
        return True
    
    async def get_queue_stats(self) -> Dict[str, Any]:
        """获取队列统计信息"""
        queue_size = await self.redis.redis.zcard(f"queue:{self.queue_name}")
        uptime = time.time() - self.start_time
        
        return {
            'queue_name': self.queue_name,
            'queue_size': queue_size,
            'max_workers': self.max_workers,
            'total_tasks': self.total_tasks,
            'completed_tasks': self.completed_tasks,
            'failed_tasks': self.failed_tasks,
            'success_rate': self.completed_tasks / max(1, self.total_tasks),
            'uptime': uptime,
            'is_running': self.is_running,
            'batch_size': self.batch_size,
            'batch_timeout': self.batch_timeout
        }
    
    def _calculate_score(self, task: Task) -> float:
        """计算任务优先级分数"""
        # 优先级越高，分数越小
        priority_score = 1000 - task.priority.value * 100
        
        # 创建时间越早，分数越小
        time_score = task.created_at
        
        # 重试次数越多，分数越大
        retry_score = task.retry_count * 10
        
        return priority_score + time_score + retry_score
    
    async def _worker(self, worker_name: str):
        """工作线程"""
        logger.info(f"工作线程启动: {worker_name}")
        
        while self.is_running:
            try:
                # 从队列获取任务
                task_id = await self._get_next_task()
                if not task_id:
                    await asyncio.sleep(0.1)
                    continue
                
                # 处理任务
                await self._process_task(task_id, worker_name)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"工作线程错误 {worker_name}: {e}")
                await asyncio.sleep(1)
        
        logger.info(f"工作线程停止: {worker_name}")
    
    async def _get_next_task(self) -> Optional[str]:
        """获取下一个任务"""
        try:
            # 使用阻塞弹出，超时1秒
            result = await self.redis.redis.bzpopmin(
                f"queue:{self.queue_name}",
                timeout=1
            )
            
            if result:
                _, task_id = result
                return task_id
            
            return None
            
        except Exception as e:
            logger.error(f"获取任务失败: {e}")
            return None
    
    async def _process_task(self, task_id: str, worker_name: str):
        """处理任务"""
        try:
            # 获取任务数据
            task_data = await self.redis.get_cache(f"task:{task_id}")
            if not task_data:
                logger.warning(f"任务不存在: {task_id}")
                return
            
            task = Task.from_dict(task_data)
            
            # 检查任务是否已被取消
            if task.status == TaskStatus.CANCELLED:
                return
            
            # 更新任务状态为处理中
            task.status = TaskStatus.PROCESSING
            task.started_at = time.time()
            await self.redis.set_cache(f"task:{task_id}", task.to_dict())
            
            # 获取任务处理器
            handler = self.task_handlers.get(task.task_type)
            if not handler:
                raise ValueError(f"未找到任务处理器: {task.task_type}")
            
            # 执行任务
            logger.info(f"开始处理任务: {task_id}, 工作线程: {worker_name}")
            
            result = await asyncio.wait_for(
                handler(task.data),
                timeout=task.timeout
            )
            
            # 任务完成
            task.status = TaskStatus.COMPLETED
            task.completed_at = time.time()
            task.result = result
            await self.redis.set_cache(f"task:{task_id}", task.to_dict())
            
            self.completed_tasks += 1
            logger.info(f"任务完成: {task_id}, 耗时: {task.completed_at - task.started_at:.2f}秒")
            
        except asyncio.TimeoutError:
            await self._handle_task_failure(task_id, "任务超时")
        except Exception as e:
            await self._handle_task_failure(task_id, str(e))
    
    async def _handle_task_failure(self, task_id: str, error: str):
        """处理任务失败"""
        try:
            task_data = await self.redis.get_cache(f"task:{task_id}")
            if not task_data:
                return
            
            task = Task.from_dict(task_data)
            task.retry_count += 1
            task.error = error
            
            if task.retry_count <= task.max_retries:
                # 重新入队
                task.status = TaskStatus.PENDING
                task.started_at = None
                
                await self.redis.set_cache(f"task:{task_id}", task.to_dict())
                
                # 重新添加到队列
                score = self._calculate_score(task)
                await self.redis.redis.zadd(
                    f"queue:{self.queue_name}",
                    {task_id: score}
                )
                
                logger.info(f"任务重试: {task_id}, 重试次数: {task.retry_count}")
            else:
                # 任务最终失败
                task.status = TaskStatus.FAILED
                task.completed_at = time.time()
                await self.redis.set_cache(f"task:{task_id}", task.to_dict())
                
                self.failed_tasks += 1
                logger.error(f"任务最终失败: {task_id}, 错误: {error}")
                
        except Exception as e:
            logger.error(f"处理任务失败时出错: {e}")
    
    async def _batch_processor(self):
        """批量处理器"""
        logger.info("批量处理器已启动")
        
        batch = []
        last_batch_time = time.time()
        
        while self.is_running:
            try:
                # 尝试获取任务
                try:
                    task_id = await asyncio.wait_for(
                        self.batch_queue.get(),
                        timeout=self.batch_timeout
                    )
                    batch.append(task_id)
                except asyncio.TimeoutError:
                    pass
                
                # 检查是否应该处理批量
                current_time = time.time()
                should_process = (
                    len(batch) >= self.batch_size or
                    (batch and current_time - last_batch_time >= self.batch_timeout)
                )
                
                if should_process and batch:
                    await self._process_batch(batch)
                    batch = []
                    last_batch_time = current_time
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"批量处理器错误: {e}")
                await asyncio.sleep(1)
        
        # 处理剩余的批量任务
        if batch:
            await self._process_batch(batch)
        
        logger.info("批量处理器已停止")
    
    async def _process_batch(self, task_ids: List[str]):
        """处理批量任务"""
        logger.info(f"处理批量任务: {len(task_ids)} 个任务")
        
        # 这里可以实现批量处理逻辑
        # 例如，将多个检测任务合并为一个批量检测请求
        
        for task_id in task_ids:
            try:
                await self._process_task(task_id, "batch-processor")
            except Exception as e:
                logger.error(f"批量处理任务失败: {task_id}, 错误: {e}")
    
    async def cleanup(self):
        """清理资源"""
        await self.stop()
        logger.info("队列管理器已清理")
