# YOLO11 高并发云服务器

基于YOLO11的高性能图像检测API服务，专为Nvidia 4090 + 16核64G内存的云服务器设计，支持高并发和稳定性。

## 🚀 特性

- **高并发处理**: 基于FastAPI异步框架，支持数千并发请求
- **GPU加速**: 充分利用Nvidia 4090的CUDA计算能力
- **批量处理**: 支持单张和批量图像检测，提高吞吐量
- **智能缓存**: Redis缓存机制，减少重复计算
- **限流保护**: 基于Redis的分布式限流，防止服务过载
- **负载均衡**: Nginx反向代理，支持多实例部署
- **健康监控**: 完整的健康检查和性能指标收集
- **容器化部署**: Docker + Docker Compose一键部署

## 📋 系统要求

### 硬件要求
- **GPU**: Nvidia RTX 4090 (24GB VRAM)
- **CPU**: 16核心处理器
- **内存**: 64GB RAM
- **存储**: 100GB可用空间 (SSD推荐)

### 软件要求
- **操作系统**: Linux (Ubuntu 24.04 LTS 推荐 / Ubuntu 20.04+ / CentOS 8+ / RHEL 8+)
- **Docker**: 20.10+
- **Docker Compose**: 2.0+
- **NVIDIA Driver**: 470+
- **NVIDIA Container Toolkit**: 1.0+
- **Python**: 3.9+ (开发环境)

## 🛠️ 快速部署

### 1. 克隆项目
```bash
git clone <repository-url>
cd yolo-server
```

### 2. 运行部署脚本
```bash
# 给脚本执行权限
chmod +x deploy.sh

# 运行部署脚本
./deploy.sh
```

### 3. 验证部署
```bash
# 检查服务状态
curl http://localhost:8000/health

# 查看API文档
open http://localhost:8000/docs
```

## 🧪 开发环境

### 设置开发环境
```bash
# 安装开发依赖
make dev-install

# 运行代码质量检查
make quality

# 运行测试
make test
```

### 开发工具
- **代码格式化**: Black + isort
- **代码检查**: flake8 + mypy + pylint
- **安全扫描**: bandit
- **测试框架**: pytest
- **预提交钩子**: pre-commit

## 📖 API文档

详细的API文档请参考 [API.md](./API.md)

### 基础信息
- **Base URL**: `http://localhost:8000`
- **API版本**: v1.0.0
- **认证**: 可选API密钥认证

### 主要端点

- `GET /health` - 健康检查
- `POST /detect` - 单张图像检测
- `POST /detect/batch` - 批量图像检测
- `GET /metrics` - 性能指标
- `GET /docs` - 交互式API文档

## ⚙️ 配置说明

### 环境变量配置

创建 `.env` 文件:

```bash
# 服务器配置
HOST=0.0.0.0
PORT=8000
ENVIRONMENT=production

# YOLO模型配置
YOLO_MODEL_PATH=/app/models/yolo11n.pt
DEVICE=cuda
BATCH_SIZE=8
MAX_WORKERS=4

# Redis配置
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=

# 限流配置
RATE_LIMIT_PER_MINUTE=100
RATE_LIMIT_BURST=200

# GPU配置
GPU_MEMORY_FRACTION=0.8
```

### 模型选择

支持多种YOLO11模型:

| 模型 | 大小 | 速度 | 精度 | 推荐场景 |
|------|------|------|------|----------|
| yolo11n.pt | 6MB | 最快 | 较低 | 实时检测 |
| yolo11s.pt | 22MB | 快 | 中等 | 平衡性能 |
| yolo11m.pt | 50MB | 中等 | 较高 | 高精度需求 |
| yolo11l.pt | 87MB | 慢 | 高 | 离线处理 |
| yolo11x.pt | 136MB | 最慢 | 最高 | 最高精度 |

## 🔧 性能优化

### 1. GPU优化
```bash
# 设置GPU内存使用比例
export GPU_MEMORY_FRACTION=0.8

# 启用GPU内存增长限制
export GPU_GROWTH_LIMIT=true
```

### 2. 批量处理优化
```bash
# 调整批量大小
export BATCH_SIZE=8  # 根据GPU内存调整

# 增加工作线程
export MAX_WORKERS=4
```

### 3. Redis优化
```bash
# 增加Redis连接数
export REDIS_MAX_CONNECTIONS=20

# 调整缓存过期时间
export CACHE_TTL=3600
```

## 🔧 管理命令

```bash
# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f yolo-server

# 重启服务
docker-compose restart yolo-server

# 停止服务
docker-compose down

# 快速测试
curl -X GET http://localhost:8000/health
```

## 📊 监控和日志

### 1. 服务监控
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3000 (admin/admin123)
- **API文档**: http://localhost:8000/docs

### 2. 日志查看
```bash
# 查看YOLO服务日志
docker-compose logs -f yolo-server

# 查看Nginx日志
docker-compose logs -f nginx

# 查看Redis日志
docker-compose logs -f redis
```

### 3. 性能指标
- 请求吞吐量 (QPS)
- 平均处理时间
- GPU利用率
- 内存使用情况
- 错误率统计

## 🚨 故障排除

### 常见问题

#### 1. GPU不可用
```bash
# 检查NVIDIA驱动
nvidia-smi

# 检查Docker GPU支持
docker run --rm --gpus all nvidia/cuda:11.8-base-ubuntu20.04 nvidia-smi
```

#### 2. 内存不足
```bash
# 减少批量大小
export BATCH_SIZE=4

# 减少工作线程
export MAX_WORKERS=2
```

#### 3. Redis连接失败
```bash
# 检查Redis状态
docker-compose ps redis

# 重启Redis
docker-compose restart redis
```

#### 4. 服务启动失败
```bash
# 查看详细日志
docker-compose logs yolo-server

# 检查端口占用
netstat -tlnp | grep :8000
```

## 🔒 安全配置

### 1. API密钥认证
```bash
# 启用API密钥认证
export ENABLE_API_KEY_AUTH=true
export API_KEYS="key1,key2,key3"
```

### 2. HTTPS配置
```bash
# 生成SSL证书
openssl req -x509 -newkey rsa:4096 -keyout key.pem -out cert.pem -days 365 -nodes

# 配置Nginx HTTPS
# 编辑 config/nginx.conf
```

### 3. 防火墙配置
```bash
# 只允许必要端口
ufw allow 80
ufw allow 443
ufw deny 8000  # 直接访问API端口
```

## 📈 性能基准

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

## 🤝 贡献指南

1. Fork 项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 打开 Pull Request

## 📚 文档

- **[API文档](./API.md)** - 完整的API接口文档
- **[架构设计](./ARCHITECTURE.md)** - 系统架构和设计说明
- **[贡献指南](./CONTRIBUTING.md)** - 开发规范和贡献指南
- **[更新日志](./CHANGELOG.md)** - 版本更新记录
- **[项目文档](./README.md)** - 项目概述和部署指南

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 📞 支持

- **文档**: [项目Wiki](wiki-url)
- **问题报告**: [GitHub Issues](issues-url)
- **讨论**: [GitHub Discussions](discussions-url)

## 🙏 致谢

- [Ultralytics](https://github.com/ultralytics/ultralytics) - YOLO11实现
- [FastAPI](https://fastapi.tiangolo.com/) - Web框架
- [Redis](https://redis.io/) - 缓存和会话管理
- [Nginx](https://nginx.org/) - 负载均衡
