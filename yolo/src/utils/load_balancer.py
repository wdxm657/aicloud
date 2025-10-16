"""
负载均衡器实现
支持多种负载均衡策略和健康检查
"""

import asyncio
import logging
import time
import random
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import aiohttp
from .redis_client import RedisClient

logger = logging.getLogger(__name__)

class LoadBalanceStrategy(Enum):
    """负载均衡策略"""
    ROUND_ROBIN = "round_robin"
    LEAST_CONNECTIONS = "least_connections"
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"
    RANDOM = "random"
    LEAST_RESPONSE_TIME = "least_response_time"

@dataclass
class ServerNode:
    """服务器节点"""
    host: str
    port: int
    weight: int = 1
    max_connections: int = 100
    timeout: int = 30
    health_check_interval: int = 30
    health_check_path: str = "/health"
    
    def __post_init__(self):
        self.url = f"http://{self.host}:{self.port}"
        self.current_connections = 0
        self.total_requests = 0
        self.total_response_time = 0.0
        self.avg_response_time = 0.0
        self.last_health_check = 0
        self.is_healthy = True
        self.consecutive_failures = 0
        self.max_failures = 3

class LoadBalancer:
    """负载均衡器"""
    
    def __init__(
        self,
        redis_client: RedisClient,
        strategy: LoadBalanceStrategy = LoadBalanceStrategy.ROUND_ROBIN,
        health_check_interval: int = 30,
        failover_threshold: int = 3
    ):
        self.redis = redis_client
        self.strategy = strategy
        self.health_check_interval = health_check_interval
        self.failover_threshold = failover_threshold
        
        self.servers: List[ServerNode] = []
        self.current_index = 0
        self.health_check_task: Optional[asyncio.Task] = None
        self.is_running = False
        
        # 统计信息
        self.total_requests = 0
        self.total_failures = 0
        self.start_time = time.time()
    
    async def add_server(self, server: ServerNode):
        """添加服务器节点"""
        self.servers.append(server)
        logger.info(f"添加服务器节点: {server.url}")
        
        # 启动健康检查
        if not self.is_running:
            await self.start_health_check()
    
    async def remove_server(self, host: str, port: int):
        """移除服务器节点"""
        self.servers = [s for s in self.servers if not (s.host == host and s.port == port)]
        logger.info(f"移除服务器节点: {host}:{port}")
    
    async def get_server(self) -> Optional[ServerNode]:
        """根据策略获取服务器节点"""
        if not self.servers:
            return None
        
        # 过滤健康的服务器
        healthy_servers = [s for s in self.servers if s.is_healthy]
        if not healthy_servers:
            logger.warning("没有健康的服务器可用")
            return None
        
        if self.strategy == LoadBalanceStrategy.ROUND_ROBIN:
            return self._round_robin(healthy_servers)
        elif self.strategy == LoadBalanceStrategy.LEAST_CONNECTIONS:
            return self._least_connections(healthy_servers)
        elif self.strategy == LoadBalanceStrategy.WEIGHTED_ROUND_ROBIN:
            return self._weighted_round_robin(healthy_servers)
        elif self.strategy == LoadBalanceStrategy.RANDOM:
            return self._random(healthy_servers)
        elif self.strategy == LoadBalanceStrategy.LEAST_RESPONSE_TIME:
            return self._least_response_time(healthy_servers)
        else:
            return self._round_robin(healthy_servers)
    
    def _round_robin(self, servers: List[ServerNode]) -> ServerNode:
        """轮询策略"""
        server = servers[self.current_index % len(servers)]
        self.current_index += 1
        return server
    
    def _least_connections(self, servers: List[ServerNode]) -> ServerNode:
        """最少连接策略"""
        return min(servers, key=lambda s: s.current_connections)
    
    def _weighted_round_robin(self, servers: List[ServerNode]) -> ServerNode:
        """加权轮询策略"""
        total_weight = sum(s.weight for s in servers)
        if total_weight == 0:
            return self._round_robin(servers)
        
        # 简单的加权轮询实现
        current_weight = 0
        selected_server = servers[0]
        
        for server in servers:
            current_weight += server.weight
            if self.current_index % current_weight < server.weight:
                selected_server = server
        
        self.current_index += 1
        return selected_server
    
    def _random(self, servers: List[ServerNode]) -> ServerNode:
        """随机策略"""
        return random.choice(servers)
    
    def _least_response_time(self, servers: List[ServerNode]) -> ServerNode:
        """最少响应时间策略"""
        return min(servers, key=lambda s: s.avg_response_time)
    
    async def start_health_check(self):
        """启动健康检查"""
        if self.is_running:
            return
        
        self.is_running = True
        self.health_check_task = asyncio.create_task(self._health_check_loop())
        logger.info("健康检查已启动")
    
    async def stop_health_check(self):
        """停止健康检查"""
        self.is_running = False
        if self.health_check_task:
            self.health_check_task.cancel()
            try:
                await self.health_check_task
            except asyncio.CancelledError:
                pass
        logger.info("健康检查已停止")
    
    async def _health_check_loop(self):
        """健康检查循环"""
        while self.is_running:
            try:
                await self._check_all_servers()
                await asyncio.sleep(self.health_check_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"健康检查循环错误: {e}")
                await asyncio.sleep(5)
    
    async def _check_all_servers(self):
        """检查所有服务器"""
        tasks = []
        for server in self.servers:
            task = asyncio.create_task(self._check_server_health(server))
            tasks.append(task)
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    async def _check_server_health(self, server: ServerNode):
        """检查单个服务器健康状态"""
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
                async with session.get(f"{server.url}{server.health_check_path}") as response:
                    if response.status == 200:
                        await self._handle_healthy_server(server)
                    else:
                        await self._handle_unhealthy_server(server, f"HTTP {response.status}")
        except Exception as e:
            await self._handle_unhealthy_server(server, str(e))
    
    async def _handle_healthy_server(self, server: ServerNode):
        """处理健康服务器"""
        if not server.is_healthy:
            logger.info(f"服务器恢复健康: {server.url}")
        
        server.is_healthy = True
        server.consecutive_failures = 0
        server.last_health_check = time.time()
    
    async def _handle_unhealthy_server(self, server: ServerNode, error: str):
        """处理不健康服务器"""
        server.consecutive_failures += 1
        server.last_health_check = time.time()
        
        if server.consecutive_failures >= self.failover_threshold:
            if server.is_healthy:
                logger.warning(f"服务器标记为不健康: {server.url}, 错误: {error}")
            server.is_healthy = False
    
    async def proxy_request(
        self,
        method: str,
        path: str,
        headers: Optional[Dict[str, str]] = None,
        data: Optional[Any] = None,
        timeout: int = 30
    ) -> Tuple[Optional[ServerNode], Optional[aiohttp.ClientResponse]]:
        """代理请求到后端服务器"""
        server = await self.get_server()
        if not server:
            return None, None
        
        try:
            # 增加连接计数
            server.current_connections += 1
            server.total_requests += 1
            self.total_requests += 1
            
            start_time = time.time()
            
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=timeout)
            ) as session:
                url = f"{server.url}{path}"
                async with session.request(
                    method=method,
                    url=url,
                    headers=headers,
                    data=data
                ) as response:
                    # 更新响应时间统计
                    response_time = time.time() - start_time
                    server.total_response_time += response_time
                    server.avg_response_time = server.total_response_time / server.total_requests
                    
                    return server, response
                    
        except Exception as e:
            logger.error(f"代理请求失败: {server.url}{path}, 错误: {e}")
            self.total_failures += 1
            await self._handle_unhealthy_server(server, str(e))
            return server, None
        finally:
            # 减少连接计数
            server.current_connections = max(0, server.current_connections - 1)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取负载均衡器统计信息"""
        uptime = time.time() - self.start_time
        healthy_servers = sum(1 for s in self.servers if s.is_healthy)
        
        return {
            'strategy': self.strategy.value,
            'total_servers': len(self.servers),
            'healthy_servers': healthy_servers,
            'total_requests': self.total_requests,
            'total_failures': self.total_failures,
            'failure_rate': self.total_failures / max(1, self.total_requests),
            'uptime': uptime,
            'servers': [
                {
                    'url': s.url,
                    'weight': s.weight,
                    'current_connections': s.current_connections,
                    'total_requests': s.total_requests,
                    'avg_response_time': s.avg_response_time,
                    'is_healthy': s.is_healthy,
                    'consecutive_failures': s.consecutive_failures,
                    'last_health_check': s.last_health_check
                }
                for s in self.servers
            ]
        }
    
    async def cleanup(self):
        """清理资源"""
        await self.stop_health_check()
        logger.info("负载均衡器已清理")
