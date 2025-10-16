"""
限流器实现
基于Redis的分布式限流
"""

import asyncio
import time
import logging
from typing import Optional, Dict, Any
from .redis_client import RedisClient

logger = logging.getLogger(__name__)

class RateLimiter:
    """基于Redis的限流器"""
    
    def __init__(
        self,
        redis_client: RedisClient,
        default_rate: int = 100,  # 每分钟请求数
        default_burst: int = 200,  # 突发请求数
        window_size: int = 60  # 时间窗口大小（秒）
    ):
        self.redis = redis_client
        self.default_rate = default_rate
        self.default_burst = default_burst
        self.window_size = window_size
        
        # 限流键前缀
        self.rate_limit_prefix = "yolo:rate_limit:"
        self.burst_prefix = "yolo:burst:"
    
    def _get_rate_limit_key(self, client_id: str) -> str:
        """获取限流键"""
        return f"{self.rate_limit_prefix}{client_id}"
    
    def _get_burst_key(self, client_id: str) -> str:
        """获取突发限制键"""
        return f"{self.burst_prefix}{client_id}"
    
    async def check_rate_limit(
        self,
        client_id: str,
        requests: int = 1,
        rate: Optional[int] = None,
        burst: Optional[int] = None
    ) -> bool:
        """
        检查是否超过限流
        
        Args:
            client_id: 客户端ID
            requests: 请求数量
            rate: 每分钟允许的请求数
            burst: 突发请求数
            window_size: 时间窗口大小（秒）
        
        Returns:
            bool: True表示允许请求，False表示被限流
        """
        try:
            rate = rate or self.default_rate
            burst = burst or self.default_burst
            
            current_time = int(time.time())
            window_start = current_time - self.window_size
            
            # 限流键
            rate_key = self._get_rate_limit_key(client_id)
            burst_key = self._get_burst_key(client_id)
            
            # 使用Redis管道操作
            pipe = self.redis.redis.pipeline()
            
            # 1. 清理过期的请求记录
            pipe.zremrangebyscore(rate_key, 0, window_start)
            
            # 2. 获取当前窗口内的请求数
            pipe.zcard(rate_key)
            
            # 3. 检查突发限制
            pipe.get(burst_key)
            
            # 4. 设置突发限制（如果不存在）
            pipe.setnx(burst_key, burst)
            
            # 5. 设置突发限制过期时间
            pipe.expire(burst_key, self.window_size)
            
            results = await pipe.execute()
            
            current_requests = results[1]
            current_burst = int(results[2]) if results[2] else burst
            
            # 检查是否超过限流
            if current_requests + requests > rate:
                logger.warning(f"客户端 {client_id} 超过限流: {current_requests + requests} > {rate}")
                return False
            
            # 检查是否超过突发限制
            if requests > current_burst:
                logger.warning(f"客户端 {client_id} 超过突发限制: {requests} > {current_burst}")
                return False
            
            # 记录请求
            await self._record_request(client_id, requests, current_time)
            
            return True
            
        except Exception as e:
            logger.error(f"限流检查失败: {e}")
            # 发生错误时允许请求通过
            return True
    
    async def _record_request(
        self,
        client_id: str,
        requests: int,
        timestamp: int
    ):
        """记录请求"""
        try:
            rate_key = self._get_rate_limit_key(client_id)
            burst_key = self._get_burst_key(client_id)
            
            pipe = self.redis.redis.pipeline()
            
            # 记录请求时间戳
            for _ in range(requests):
                pipe.zadd(rate_key, {str(timestamp): timestamp})
            
            # 减少突发限制
            pipe.decrby(burst_key, requests)
            
            # 设置过期时间
            pipe.expire(rate_key, self.window_size * 2)
            pipe.expire(burst_key, self.window_size)
            
            await pipe.execute()
            
        except Exception as e:
            logger.error(f"记录请求失败: {e}")
    
    async def get_rate_limit_status(
        self,
        client_id: str,
        rate: Optional[int] = None
    ) -> Dict[str, Any]:
        """获取限流状态"""
        try:
            rate = rate or self.default_rate
            current_time = int(time.time())
            window_start = current_time - self.window_size
            
            rate_key = self._get_rate_limit_key(client_id)
            burst_key = self._get_burst_key(client_id)
            
            # 获取当前请求数
            current_requests = await self.redis.redis.zcount(rate_key, window_start, current_time)
            
            # 获取剩余突发限制
            remaining_burst = await self.redis.redis.get(burst_key)
            remaining_burst = int(remaining_burst) if remaining_burst else self.default_burst
            
            return {
                'client_id': client_id,
                'current_requests': current_requests,
                'rate_limit': rate,
                'remaining_requests': max(0, rate - current_requests),
                'remaining_burst': max(0, remaining_burst),
                'window_size': self.window_size,
                'reset_time': current_time + self.window_size
            }
            
        except Exception as e:
            logger.error(f"获取限流状态失败: {e}")
            return {}
    
    async def reset_rate_limit(self, client_id: str) -> bool:
        """重置限流"""
        try:
            rate_key = self._get_rate_limit_key(client_id)
            burst_key = self._get_burst_key(client_id)
            
            pipe = self.redis.redis.pipeline()
            pipe.delete(rate_key)
            pipe.delete(burst_key)
            
            results = await pipe.execute()
            return any(results)
            
        except Exception as e:
            logger.error(f"重置限流失败: {e}")
            return False
    
    async def set_rate_limit(
        self,
        client_id: str,
        rate: int,
        burst: Optional[int] = None
    ) -> bool:
        """设置限流参数"""
        try:
            burst = burst or rate * 2
            
            # 这里可以实现动态调整限流参数
            # 暂时只记录日志
            logger.info(f"设置客户端 {client_id} 限流参数: rate={rate}, burst={burst}")
            
            return True
            
        except Exception as e:
            logger.error(f"设置限流参数失败: {e}")
            return False
