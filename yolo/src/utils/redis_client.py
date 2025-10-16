"""
Redis客户端管理
支持连接池、缓存和会话管理
"""

import asyncio
import json
import logging
import time
from typing import Any, Dict, List, Optional, Union
import redis.asyncio as redis
from redis.asyncio import ConnectionPool
import hashlib
import pickle
import base64

logger = logging.getLogger(__name__)

class RedisClient:
    """Redis异步客户端"""
    
    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        db: int = 0,
        password: Optional[str] = None,
        max_connections: int = 20,
        socket_keepalive: bool = True,
        socket_keepalive_options: Dict = None,
        retry_on_timeout: bool = True,
        decode_responses: bool = True
    ):
        self.host = host
        self.port = port
        self.db = db
        self.password = password
        self.max_connections = max_connections
        
        # 连接池配置
        self.pool: Optional[ConnectionPool] = None
        self.redis: Optional[redis.Redis] = None
        
        # 缓存配置
        self.cache_prefix = "yolo:cache:"
        self.session_prefix = "yolo:session:"
        self.queue_prefix = "yolo:queue:"
        self.metrics_prefix = "yolo:metrics:"
        
        # 默认缓存过期时间（秒）
        self.default_cache_ttl = 3600  # 1小时
        self.session_ttl = 86400  # 24小时
        
        # 连接池选项
        self.pool_kwargs = {
            'socket_keepalive': socket_keepalive,
            'socket_keepalive_options': socket_keepalive_options or {},
            'retry_on_timeout': retry_on_timeout,
            'decode_responses': decode_responses
        }
    
    async def connect(self):
        """建立Redis连接"""
        try:
            # 创建连接池
            self.pool = ConnectionPool(
                host=self.host,
                port=self.port,
                db=self.db,
                password=self.password,
                max_connections=self.max_connections,
                **self.pool_kwargs
            )
            
            # 创建Redis客户端
            self.redis = redis.Redis(connection_pool=self.pool)
            
            # 测试连接
            await self.redis.ping()
            
            logger.info(f"Redis连接成功: {self.host}:{self.port}/{self.db}")
            
        except Exception as e:
            logger.error(f"Redis连接失败: {e}")
            raise
    
    async def disconnect(self):
        """断开Redis连接"""
        if self.redis:
            await self.redis.close()
        if self.pool:
            await self.pool.disconnect()
        logger.info("Redis连接已断开")
    
    async def ping(self) -> bool:
        """检查连接状态"""
        try:
            result = await self.redis.ping()
            return result is True
        except Exception as e:
            logger.error(f"Redis ping失败: {e}")
            return False
    
    # 缓存操作
    def _get_cache_key(self, key: str) -> str:
        """获取缓存键"""
        return f"{self.cache_prefix}{key}"
    
    def _get_session_key(self, session_id: str) -> str:
        """获取会话键"""
        return f"{self.session_prefix}{session_id}"
    
    def _get_queue_key(self, queue_name: str) -> str:
        """获取队列键"""
        return f"{self.queue_prefix}{queue_name}"
    
    def _get_metrics_key(self, metric_name: str) -> str:
        """获取指标键"""
        return f"{self.metrics_prefix}{metric_name}"
    
    def _serialize_value(self, value: Any) -> str:
        """序列化值"""
        try:
            # 尝试JSON序列化
            return json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            # 如果JSON失败，使用pickle
            pickled = pickle.dumps(value)
            return base64.b64encode(pickled).decode('utf-8')
    
    def _deserialize_value(self, value: str) -> Any:
        """反序列化值"""
        try:
            # 尝试JSON反序列化
            return json.loads(value)
        except (TypeError, ValueError, json.JSONDecodeError):
            try:
                # 如果JSON失败，尝试pickle
                pickled = base64.b64decode(value.encode('utf-8'))
                return pickle.loads(pickled)
            except Exception:
                # 如果都失败，返回原始字符串
                return value
    
    async def set_cache(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None
    ) -> bool:
        """设置缓存"""
        try:
            cache_key = self._get_cache_key(key)
            serialized_value = self._serialize_value(value)
            ttl = ttl or self.default_cache_ttl
            
            result = await self.redis.setex(cache_key, ttl, serialized_value)
            return result is True
            
        except Exception as e:
            logger.error(f"设置缓存失败: {e}")
            return False
    
    async def get_cache(self, key: str) -> Optional[Any]:
        """获取缓存"""
        try:
            cache_key = self._get_cache_key(key)
            value = await self.redis.get(cache_key)
            
            if value is None:
                return None
            
            return self._deserialize_value(value)
            
        except Exception as e:
            logger.error(f"获取缓存失败: {e}")
            return None
    
    async def delete_cache(self, key: str) -> bool:
        """删除缓存"""
        try:
            cache_key = self._get_cache_key(key)
            result = await self.redis.delete(cache_key)
            return result > 0
            
        except Exception as e:
            logger.error(f"删除缓存失败: {e}")
            return False
    
    async def exists_cache(self, key: str) -> bool:
        """检查缓存是否存在"""
        try:
            cache_key = self._get_cache_key(key)
            result = await self.redis.exists(cache_key)
            return result > 0
            
        except Exception as e:
            logger.error(f"检查缓存存在性失败: {e}")
            return False
    
    # 会话管理
    async def create_session(
        self,
        session_id: str,
        data: Dict[str, Any],
        ttl: Optional[int] = None
    ) -> bool:
        """创建会话"""
        try:
            session_key = self._get_session_key(session_id)
            ttl = ttl or self.session_ttl
            
            result = await self.redis.setex(
                session_key,
                ttl,
                self._serialize_value(data)
            )
            return result is True
            
        except Exception as e:
            logger.error(f"创建会话失败: {e}")
            return False
    
    async def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """获取会话"""
        try:
            session_key = self._get_session_key(session_id)
            value = await self.redis.get(session_key)
            
            if value is None:
                return None
            
            return self._deserialize_value(value)
            
        except Exception as e:
            logger.error(f"获取会话失败: {e}")
            return None
    
    async def update_session(
        self,
        session_id: str,
        data: Dict[str, Any],
        ttl: Optional[int] = None
    ) -> bool:
        """更新会话"""
        try:
            session_key = self._get_session_key(session_id)
            ttl = ttl or self.session_ttl
            
            # 获取现有数据
            existing_data = await self.get_session(session_id) or {}
            
            # 合并数据
            existing_data.update(data)
            
            result = await self.redis.setex(
                session_key,
                ttl,
                self._serialize_value(existing_data)
            )
            return result is True
            
        except Exception as e:
            logger.error(f"更新会话失败: {e}")
            return False
    
    async def delete_session(self, session_id: str) -> bool:
        """删除会话"""
        try:
            session_key = self._get_session_key(session_id)
            result = await self.redis.delete(session_key)
            return result > 0
            
        except Exception as e:
            logger.error(f"删除会话失败: {e}")
            return False
    
    # 队列操作
    async def push_to_queue(
        self,
        queue_name: str,
        data: Any,
        priority: int = 0
    ) -> bool:
        """推送到队列"""
        try:
            queue_key = self._get_queue_key(queue_name)
            
            # 使用有序集合实现优先级队列
            score = time.time() + (1000 - priority)  # 优先级越高，分数越小
            value = self._serialize_value(data)
            
            result = await self.redis.zadd(queue_key, {value: score})
            return result > 0
            
        except Exception as e:
            logger.error(f"推送到队列失败: {e}")
            return False
    
    async def pop_from_queue(
        self,
        queue_name: str,
        timeout: int = 0
    ) -> Optional[Any]:
        """从队列弹出"""
        try:
            queue_key = self._get_queue_key(queue_name)
            
            # 使用阻塞弹出
            result = await self.redis.bzpopmin(queue_key, timeout=timeout)
            
            if result is None:
                return None
            
            _, value = result
            return self._deserialize_value(value)
            
        except Exception as e:
            logger.error(f"从队列弹出失败: {e}")
            return None
    
    async def get_queue_size(self, queue_name: str = "default") -> int:
        """获取队列大小"""
        try:
            queue_key = self._get_queue_key(queue_name)
            return await self.redis.zcard(queue_key)
            
        except Exception as e:
            logger.error(f"获取队列大小失败: {e}")
            return 0
    
    # 指标操作
    async def increment_counter(
        self,
        metric_name: str,
        value: int = 1,
        ttl: Optional[int] = None
    ) -> int:
        """增加计数器"""
        try:
            metric_key = self._get_metrics_key(metric_name)
            
            # 使用管道操作
            pipe = self.redis.pipeline()
            pipe.incrby(metric_key, value)
            if ttl:
                pipe.expire(metric_key, ttl)
            
            results = await pipe.execute()
            return results[0]
            
        except Exception as e:
            logger.error(f"增加计数器失败: {e}")
            return 0
    
    async def set_gauge(
        self,
        metric_name: str,
        value: Union[int, float],
        ttl: Optional[int] = None
    ) -> bool:
        """设置仪表值"""
        try:
            metric_key = self._get_metrics_key(metric_name)
            
            pipe = self.redis.pipeline()
            pipe.set(metric_key, str(value))
            if ttl:
                pipe.expire(metric_key, ttl)
            
            results = await pipe.execute()
            return results[0] is True
            
        except Exception as e:
            logger.error(f"设置仪表值失败: {e}")
            return False
    
    async def get_counter(self, metric_name: str) -> int:
        """获取计数器值"""
        try:
            metric_key = self._get_metrics_key(metric_name)
            value = await self.redis.get(metric_key)
            return int(value) if value else 0
            
        except Exception as e:
            logger.error(f"获取计数器值失败: {e}")
            return 0
    
    async def get_gauge(self, metric_name: str) -> float:
        """获取仪表值"""
        try:
            metric_key = self._get_metrics_key(metric_name)
            value = await self.redis.get(metric_key)
            return float(value) if value else 0.0
            
        except Exception as e:
            logger.error(f"获取仪表值失败: {e}")
            return 0.0
    
    # 统计信息
    async def get_active_connections(self) -> int:
        """获取活跃连接数"""
        try:
            info = await self.redis.info('clients')
            return info.get('connected_clients', 0)
            
        except Exception as e:
            logger.error(f"获取活跃连接数失败: {e}")
            return 0
    
    async def get_memory_usage(self) -> Dict[str, Any]:
        """获取内存使用情况"""
        try:
            info = await self.redis.info('memory')
            return {
                'used_memory': info.get('used_memory', 0),
                'used_memory_human': info.get('used_memory_human', '0B'),
                'used_memory_peak': info.get('used_memory_peak', 0),
                'used_memory_peak_human': info.get('used_memory_peak_human', '0B'),
                'used_memory_rss': info.get('used_memory_rss', 0),
                'used_memory_rss_human': info.get('used_memory_rss_human', '0B')
            }
            
        except Exception as e:
            logger.error(f"获取内存使用情况失败: {e}")
            return {}
    
    # 缓存键生成
    def generate_cache_key(
        self,
        prefix: str,
        *args,
        **kwargs
    ) -> str:
        """生成缓存键"""
        # 将参数转换为字符串并排序
        key_parts = [prefix]
        
        for arg in args:
            key_parts.append(str(arg))
        
        for key, value in sorted(kwargs.items()):
            key_parts.append(f"{key}:{value}")
        
        # 生成哈希值
        key_string = ":".join(key_parts)
        return hashlib.md5(key_string.encode()).hexdigest()
