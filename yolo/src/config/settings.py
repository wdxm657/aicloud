"""应用配置设置.

支持环境变量和配置文件，遵循阿里云和Google代码规范。
"""

import os
from typing import List, Optional

from pydantic import BaseSettings, Field

class Settings(BaseSettings):
    """应用配置类.

    包含所有应用配置项，支持环境变量覆盖。
    """

    # 服务器配置
    HOST: str = Field(default="0.0.0.0", description="服务器主机地址")
    PORT: int = Field(default=8000, description="服务器端口")
    WORKERS: int = Field(default=1, description="工作进程数")
    
    # YOLO模型配置
    YOLO_MODEL_PATH: str = Field(
        default="yolo11n.pt",
        description="YOLO模型文件路径"
    )
    DEVICE: str = Field(default="cuda", description="推理设备")
    BATCH_SIZE: int = Field(default=8, description="批量处理大小")
    MAX_WORKERS: int = Field(default=4, description="最大工作线程数")
    
    # Redis配置
    REDIS_HOST: str = Field(default="localhost", description="Redis主机")
    REDIS_PORT: int = Field(default=6379, description="Redis端口")
    REDIS_DB: int = Field(default=0, description="Redis数据库")
    REDIS_PASSWORD: Optional[str] = Field(default=None, description="Redis密码")
    REDIS_MAX_CONNECTIONS: int = Field(default=20, description="Redis最大连接数")
    
    # 限流配置
    RATE_LIMIT_PER_MINUTE: int = Field(default=100, description="每分钟请求限制")
    RATE_LIMIT_BURST: int = Field(default=200, description="突发请求限制")
    RATE_LIMIT_WINDOW: int = Field(default=60, description="限流时间窗口（秒）")
    
    # 缓存配置
    CACHE_TTL: int = Field(default=3600, description="缓存过期时间（秒）")
    SESSION_TTL: int = Field(default=86400, description="会话过期时间（秒）")
    
    # CORS配置
    ALLOWED_ORIGINS: List[str] = Field(
        default=["*"],
        description="允许的跨域来源"
    )
    
    # 日志配置
    LOG_LEVEL: str = Field(default="INFO", description="日志级别")
    LOG_FORMAT: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        description="日志格式"
    )
    
    # 性能配置
    MAX_IMAGE_SIZE: int = Field(default=10 * 1024 * 1024, description="最大图像大小（字节）")
    MAX_BATCH_SIZE: int = Field(default=32, description="最大批量大小")
    REQUEST_TIMEOUT: int = Field(default=30, description="请求超时时间（秒）")
    
    # 监控配置
    METRICS_UPDATE_INTERVAL: int = Field(default=60, description="指标更新间隔（秒）")
    HEALTH_CHECK_INTERVAL: int = Field(default=30, description="健康检查间隔（秒）")
    
    # GPU配置
    GPU_MEMORY_FRACTION: float = Field(default=0.8, description="GPU内存使用比例")
    GPU_GROWTH_LIMIT: bool = Field(default=True, description="是否限制GPU内存增长")
    
    # 安全配置
    API_KEY_HEADER: str = Field(default="X-API-Key", description="API密钥头")
    API_KEYS: List[str] = Field(default=[], description="有效的API密钥列表")
    ENABLE_API_KEY_AUTH: bool = Field(default=False, description="是否启用API密钥认证")
    
    # 文件上传配置
    UPLOAD_DIR: str = Field(default="/tmp/uploads", description="文件上传目录")
    ALLOWED_IMAGE_FORMATS: List[str] = Field(
        default=["jpg", "jpeg", "png", "bmp", "tiff"],
        description="允许的图像格式"
    )
    
    # 环境配置
    ENVIRONMENT: str = Field(default="development", description="运行环境")
    DEBUG: bool = Field(default=False, description="调试模式")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        # 根据环境设置默认值
        if self.ENVIRONMENT == "production":
            self.DEBUG = False
            self.LOG_LEVEL = "WARNING"
        elif self.ENVIRONMENT == "development":
            self.DEBUG = True
            self.LOG_LEVEL = "DEBUG"
        
        # 自动检测GPU
        if self.DEVICE == "cuda":
            try:
                import torch
                if not torch.cuda.is_available():
                    self.DEVICE = "cpu"
                    print("CUDA不可用，切换到CPU模式")
            except ImportError:
                self.DEVICE = "cpu"
                print("PyTorch未安装，使用CPU模式")
    
    @property
    def redis_url(self) -> str:
        """Redis连接URL"""
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        else:
            return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
    
    @property
    def is_production(self) -> bool:
        """是否为生产环境"""
        return self.ENVIRONMENT == "production"
    
    @property
    def is_development(self) -> bool:
        """是否为开发环境"""
        return self.ENVIRONMENT == "development"
    
    def get_cors_origins(self) -> List[str]:
        """获取CORS来源列表"""
        if "*" in self.ALLOWED_ORIGINS:
            return ["*"]
        return self.ALLOWED_ORIGINS
    
    def validate_config(self) -> List[str]:
        """验证配置"""
        errors = []
        
        # 验证端口
        if not (1 <= self.PORT <= 65535):
            errors.append(f"端口必须在1-65535之间: {self.PORT}")
        
        # 验证批量大小
        if self.BATCH_SIZE <= 0:
            errors.append(f"批量大小必须大于0: {self.BATCH_SIZE}")
        
        # 验证最大工作线程数
        if self.MAX_WORKERS <= 0:
            errors.append(f"最大工作线程数必须大于0: {self.MAX_WORKERS}")
        
        # 验证限流配置
        if self.RATE_LIMIT_PER_MINUTE <= 0:
            errors.append(f"每分钟请求限制必须大于0: {self.RATE_LIMIT_PER_MINUTE}")
        
        if self.RATE_LIMIT_BURST <= 0:
            errors.append(f"突发请求限制必须大于0: {self.RATE_LIMIT_BURST}")
        
        # 验证GPU内存比例
        if not (0.0 < self.GPU_MEMORY_FRACTION <= 1.0):
            errors.append(f"GPU内存使用比例必须在0-1之间: {self.GPU_MEMORY_FRACTION}")
        
        return errors
    
    def setup_gpu(self):
        """设置GPU配置"""
        if self.DEVICE == "cuda":
            try:
                import torch
                if torch.cuda.is_available():
                    # 设置GPU内存增长限制
                    if self.GPU_GROWTH_LIMIT:
                        torch.cuda.empty_cache()
                    
                    # 设置内存使用比例
                    if hasattr(torch.cuda, 'set_per_process_memory_fraction'):
                        torch.cuda.set_per_process_memory_fraction(self.GPU_MEMORY_FRACTION)
                    
                    print(f"GPU配置完成: 设备={torch.cuda.get_device_name()}, 内存比例={self.GPU_MEMORY_FRACTION}")
                else:
                    print("CUDA不可用，使用CPU模式")
                    self.DEVICE = "cpu"
            except ImportError:
                print("PyTorch未安装，使用CPU模式")
                self.DEVICE = "cpu"
    
    def create_directories(self):
        """创建必要的目录"""
        directories = [
            self.UPLOAD_DIR,
            os.path.dirname(self.YOLO_MODEL_PATH) if os.path.dirname(self.YOLO_MODEL_PATH) else "."
        ]
        
        for directory in directories:
            if directory and not os.path.exists(directory):
                os.makedirs(directory, exist_ok=True)
                print(f"创建目录: {directory}")

# 全局配置实例
settings = Settings()
