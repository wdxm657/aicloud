"""
指标收集器
收集和存储服务性能指标
"""

import asyncio
import time
import logging
from typing import Dict, Any, List, Optional
from collections import defaultdict, deque
from .redis_client import RedisClient

logger = logging.getLogger(__name__)

class MetricsCollector:
    """指标收集器"""
    
    def __init__(self, redis_client: RedisClient):
        self.redis = redis_client
        
        # 内存中的指标缓存
        self.request_times = deque(maxlen=1000)  # 最近1000次请求的处理时间
        self.error_counts = defaultdict(int)  # 错误计数
        self.success_counts = defaultdict(int)  # 成功计数
        
        # 指标键前缀
        self.metrics_prefix = "yolo:metrics:"
        
        # 指标更新间隔
        self.update_interval = 60  # 60秒
        self.last_update = 0
    
    def _get_metric_key(self, metric_name: str) -> str:
        """获取指标键"""
        return f"{self.metrics_prefix}{metric_name}"
    
    async def record_request(
        self,
        processing_time: float,
        success: bool = True,
        endpoint: str = "detect",
        client_id: Optional[str] = None
    ):
        """记录请求指标"""
        try:
            current_time = time.time()
            
            # 更新内存缓存
            self.request_times.append(processing_time)
            
            if success:
                self.success_counts[endpoint] += 1
            else:
                self.error_counts[endpoint] += 1
            
            # 定期更新Redis
            if current_time - self.last_update > self.update_interval:
                await self._update_redis_metrics()
                self.last_update = current_time
            
        except Exception as e:
            logger.error(f"记录请求指标失败: {e}")
    
    async def record_batch_request(
        self,
        batch_size: int,
        processing_time: float,
        success: bool = True,
        endpoint: str = "detect_batch"
    ):
        """记录批量请求指标"""
        try:
            current_time = time.time()
            
            # 计算平均处理时间
            avg_processing_time = processing_time / batch_size if batch_size > 0 else 0
            
            # 更新内存缓存
            for _ in range(batch_size):
                self.request_times.append(avg_processing_time)
            
            if success:
                self.success_counts[endpoint] += 1
            else:
                self.error_counts[endpoint] += 1
            
            # 记录批量处理指标
            await self.redis.increment_counter(
                "batch_requests_total",
                value=1,
                ttl=86400  # 24小时
            )
            
            await self.redis.increment_counter(
                "batch_requests_processed",
                value=batch_size,
                ttl=86400
            )
            
            # 定期更新Redis
            if current_time - self.last_update > self.update_interval:
                await self._update_redis_metrics()
                self.last_update = current_time
            
        except Exception as e:
            logger.error(f"记录批量请求指标失败: {e}")
    
    async def _update_redis_metrics(self):
        """更新Redis中的指标"""
        try:
            current_time = time.time()
            
            # 计算平均处理时间
            avg_processing_time = (
                sum(self.request_times) / len(self.request_times)
                if self.request_times else 0.0
            )
            
            # 计算P95和P99处理时间
            if self.request_times:
                sorted_times = sorted(self.request_times)
                p95_index = int(len(sorted_times) * 0.95)
                p99_index = int(len(sorted_times) * 0.99)
                
                p95_time = sorted_times[p95_index] if p95_index < len(sorted_times) else 0.0
                p99_time = sorted_times[p99_index] if p99_index < len(sorted_times) else 0.0
            else:
                p95_time = 0.0
                p99_time = 0.0
            
            # 更新Redis指标
            await self.redis.set_gauge("avg_processing_time", avg_processing_time, ttl=3600)
            await self.redis.set_gauge("p95_processing_time", p95_time, ttl=3600)
            await self.redis.set_gauge("p99_processing_time", p99_time, ttl=3600)
            
            # 更新成功/错误计数
            for endpoint, count in self.success_counts.items():
                await self.redis.increment_counter(
                    f"success_count_{endpoint}",
                    value=count,
                    ttl=86400
                )
            
            for endpoint, count in self.error_counts.items():
                await self.redis.increment_counter(
                    f"error_count_{endpoint}",
                    value=count,
                    ttl=86400
                )
            
            # 清空内存缓存
            self.request_times.clear()
            self.success_counts.clear()
            self.error_counts.clear()
            
        except Exception as e:
            logger.error(f"更新Redis指标失败: {e}")
    
    async def get_total_requests(self) -> int:
        """获取总请求数"""
        try:
            total = 0
            
            # 从Redis获取各端点的请求数
            endpoints = ["detect", "detect_batch"]
            for endpoint in endpoints:
                success_count = await self.redis.get_counter(f"success_count_{endpoint}")
                error_count = await self.redis.get_counter(f"error_count_{endpoint}")
                total += success_count + error_count
            
            return total
            
        except Exception as e:
            logger.error(f"获取总请求数失败: {e}")
            return 0
    
    async def get_avg_processing_time(self) -> float:
        """获取平均处理时间"""
        try:
            return await self.redis.get_gauge("avg_processing_time")
        except Exception as e:
            logger.error(f"获取平均处理时间失败: {e}")
            return 0.0
    
    async def get_success_rate(self) -> float:
        """获取成功率"""
        try:
            total_requests = await self.get_total_requests()
            if total_requests == 0:
                return 0.0
            
            total_errors = 0
            endpoints = ["detect", "detect_batch"]
            for endpoint in endpoints:
                error_count = await self.redis.get_counter(f"error_count_{endpoint}")
                total_errors += error_count
            
            success_rate = (total_requests - total_errors) / total_requests
            return success_rate
            
        except Exception as e:
            logger.error(f"获取成功率失败: {e}")
            return 0.0
    
    async def get_all_metrics(self) -> Dict[str, Any]:
        """获取所有指标"""
        try:
            current_time = time.time()
            
            # 基础指标
            total_requests = await self.get_total_requests()
            avg_processing_time = await self.get_avg_processing_time()
            success_rate = await self.get_success_rate()
            
            # 详细指标
            p95_time = await self.redis.get_gauge("p95_processing_time")
            p99_time = await self.redis.get_gauge("p99_processing_time")
            
            # 各端点指标
            endpoint_metrics = {}
            endpoints = ["detect", "detect_batch"]
            for endpoint in endpoints:
                success_count = await self.redis.get_counter(f"success_count_{endpoint}")
                error_count = await self.redis.get_counter(f"error_count_{endpoint}")
                
                endpoint_metrics[endpoint] = {
                    'success_count': success_count,
                    'error_count': error_count,
                    'total_count': success_count + error_count,
                    'success_rate': success_count / (success_count + error_count) if (success_count + error_count) > 0 else 0.0
                }
            
            # 批量处理指标
            batch_requests_total = await self.redis.get_counter("batch_requests_total")
            batch_requests_processed = await self.redis.get_counter("batch_requests_processed")
            
            return {
                'timestamp': current_time,
                'total_requests': total_requests,
                'avg_processing_time': avg_processing_time,
                'p95_processing_time': p95_time,
                'p99_processing_time': p99_time,
                'success_rate': success_rate,
                'endpoint_metrics': endpoint_metrics,
                'batch_metrics': {
                    'total_batch_requests': batch_requests_total,
                    'total_processed_images': batch_requests_processed,
                    'avg_batch_size': batch_requests_processed / batch_requests_total if batch_requests_total > 0 else 0.0
                },
                'memory_metrics': {
                    'request_times_cache_size': len(self.request_times),
                    'success_counts_size': len(self.success_counts),
                    'error_counts_size': len(self.error_counts)
                }
            }
            
        except Exception as e:
            logger.error(f"获取所有指标失败: {e}")
            return {}
    
    async def reset_metrics(self) -> bool:
        """重置所有指标"""
        try:
            # 清空内存缓存
            self.request_times.clear()
            self.success_counts.clear()
            self.error_counts.clear()
            
            # 清空Redis指标
            pattern = f"{self.metrics_prefix}*"
            keys = await self.redis.redis.keys(pattern)
            
            if keys:
                await self.redis.redis.delete(*keys)
            
            logger.info("指标已重置")
            return True
            
        except Exception as e:
            logger.error(f"重置指标失败: {e}")
            return False
    
    async def get_health_metrics(self) -> Dict[str, Any]:
        """获取健康检查指标"""
        try:
            current_time = time.time()
            
            # 基础健康指标
            total_requests = await self.get_total_requests()
            avg_processing_time = await self.get_avg_processing_time()
            success_rate = await self.get_success_rate()
            
            # 最近1小时的请求数
            recent_requests = await self.redis.get_counter("recent_requests_1h")
            
            # 错误率
            error_rate = 1.0 - success_rate
            
            # 健康状态判断
            is_healthy = (
                success_rate >= 0.95 and  # 成功率 >= 95%
                avg_processing_time <= 2.0 and  # 平均处理时间 <= 2秒
                error_rate <= 0.05  # 错误率 <= 5%
            )
            
            return {
                'timestamp': current_time,
                'is_healthy': is_healthy,
                'total_requests': total_requests,
                'recent_requests_1h': recent_requests,
                'avg_processing_time': avg_processing_time,
                'success_rate': success_rate,
                'error_rate': error_rate,
                'health_score': success_rate * (1.0 - min(avg_processing_time / 2.0, 1.0))
            }
            
        except Exception as e:
            logger.error(f"获取健康指标失败: {e}")
            return {
                'timestamp': time.time(),
                'is_healthy': False,
                'error': str(e)
            }
