#!/bin/bash

# YOLO11 高并发云服务器部署脚本
# 适用于Nvidia 4090 + 16核64G内存的Linux云服务器

set -e

echo "🚀 开始部署YOLO11高并发云服务器..."

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查系统要求
check_requirements() {
    log_info "检查系统要求..."
    
    # 检查操作系统
    if [[ "$OSTYPE" != "linux-gnu"* ]]; then
        log_error "此脚本仅支持Linux系统"
        exit 1
    fi
    
    # 检查Ubuntu版本
    if command -v lsb_release &> /dev/null; then
        ubuntu_version=$(lsb_release -rs)
        log_info "检测到Ubuntu版本: $ubuntu_version"
        if [[ "$ubuntu_version" < "20.04" ]]; then
            log_warning "建议使用Ubuntu 20.04或更高版本"
        fi
    fi
    
    # 检查是否为root用户
    if [[ $EUID -eq 0 ]]; then
        log_warning "建议不要使用root用户运行此脚本"
    fi
    
    # 检查Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker未安装，请先安装Docker"
        log_info "安装命令: curl -fsSL https://get.docker.com -o get-docker.sh && sh get-docker.sh"
        exit 1
    fi
    
    # 检查Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        log_error "Docker Compose未安装，请先安装Docker Compose"
        log_info "安装命令: sudo curl -L \"https://github.com/docker/compose/releases/download/v2.20.0/docker-compose-\$(uname -s)-\$(uname -m)\" -o /usr/local/bin/docker-compose && sudo chmod +x /usr/local/bin/docker-compose"
        exit 1
    fi
    
    # 检查Docker是否运行
    if ! docker ps &> /dev/null; then
        log_error "Docker服务未运行，请启动Docker服务"
        log_info "启动命令: sudo systemctl start docker"
        exit 1
    fi
    
    # 检查NVIDIA Docker支持
    if ! docker run --rm --gpus all nvidia/cuda:12.1-base-ubuntu24.04 nvidia-smi &> /dev/null; then
        log_warning "NVIDIA Docker支持未检测到，将使用CPU模式"
        log_info "如需GPU支持，请安装NVIDIA Container Toolkit"
        log_info "Ubuntu 24.04安装指南: https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html"
        log_info "快速安装命令:"
        log_info "  curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg"
        log_info "  curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list"
        log_info "  sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit"
        log_info "  sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker"
    else
        log_success "NVIDIA Docker支持已检测到"
    fi
    
    # 检查可用内存
    total_mem=$(free -g | awk '/^Mem:/{print $2}')
    if [ "$total_mem" -lt 32 ]; then
        log_warning "系统内存少于32GB，可能影响性能"
    else
        log_success "系统内存充足: ${total_mem}GB"
    fi
    
    # 检查可用磁盘空间
    available_space=$(df -BG . | awk 'NR==2{print $4}' | sed 's/G//')
    if [ "$available_space" -lt 50 ]; then
        log_warning "可用磁盘空间少于50GB，可能影响部署"
    else
        log_success "磁盘空间充足: ${available_space}GB"
    fi
    
    # 检查网络连接
    if ! ping -c 1 8.8.8.8 &> /dev/null; then
        log_warning "网络连接可能有问题，请检查网络设置"
    else
        log_success "网络连接正常"
    fi
}

# 创建必要的目录
create_directories() {
    log_info "创建必要的目录..."
    
    directories=(
        "models"
        "logs"
        "uploads"
        "cache"
        "config/ssl"
        "config/grafana"
    )
    
    for dir in "${directories[@]}"; do
        mkdir -p "$dir"
        log_success "创建目录: $dir"
    done
    
    # 设置权限
    chmod 755 models logs uploads cache
    chmod 700 config/ssl
}

# 下载YOLO模型
download_models() {
    log_info "下载YOLO11模型..."
    
    models=(
        "yolo11n.pt"
        "yolo11s.pt"
        "yolo11m.pt"
        "yolo11l.pt"
        "yolo11x.pt"
    )
    
    base_url="https://github.com/ultralytics/assets/releases/download/v8.2.0/"
    
    for model in "${models[@]}"; do
        if [ ! -f "models/$model" ]; then
            log_info "下载模型: $model"
            if wget -O "models/$model" "$base_url$model"; then
                log_success "模型下载完成: $model"
            else
                log_warning "模型下载失败: $model"
            fi
        else
            log_info "模型已存在: $model"
        fi
    done
}

# 创建环境配置文件
create_env_file() {
    log_info "创建环境配置文件..."
    
    cat > .env << EOF
# YOLO11 高并发云服务器环境配置

# 服务器配置
HOST=0.0.0.0
PORT=8000
WORKERS=1
ENVIRONMENT=production
DEBUG=false

# YOLO模型配置
YOLO_MODEL_PATH=/app/models/yolo11n.pt
DEVICE=cuda
BATCH_SIZE=8
MAX_WORKERS=4

# Redis配置
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=
REDIS_MAX_CONNECTIONS=20

# 限流配置
RATE_LIMIT_PER_MINUTE=100
RATE_LIMIT_BURST=200
RATE_LIMIT_WINDOW=60

# 缓存配置
CACHE_TTL=3600
SESSION_TTL=86400

# 性能配置
MAX_IMAGE_SIZE=10485760
MAX_BATCH_SIZE=32
REQUEST_TIMEOUT=30

# GPU配置
GPU_MEMORY_FRACTION=0.8
GPU_GROWTH_LIMIT=true

# 监控配置
METRICS_UPDATE_INTERVAL=60
HEALTH_CHECK_INTERVAL=30

# 日志配置
LOG_LEVEL=INFO

# 安全配置
ENABLE_API_KEY_AUTH=false
API_KEYS=

# 文件上传配置
UPLOAD_DIR=/app/uploads
ALLOWED_IMAGE_FORMATS=jpg,jpeg,png,bmp,tiff
EOF
    
    log_success "环境配置文件已创建"
}

# 构建Docker镜像
build_images() {
    log_info "构建Docker镜像..."
    
    # 构建YOLO服务器镜像
    log_info "构建YOLO服务器镜像..."
    if docker build -t yolo-server:latest .; then
        log_success "YOLO服务器镜像构建成功"
    else
        log_error "YOLO服务器镜像构建失败"
        exit 1
    fi
}

# 启动服务
start_services() {
    log_info "启动服务..."
    
    # 启动Redis
    log_info "启动Redis服务..."
    docker-compose up -d redis
    
    # 等待Redis启动
    log_info "等待Redis启动..."
    sleep 10
    
    # 检查Redis健康状态
    if docker-compose exec -T redis redis-cli ping | grep -q "PONG"; then
        log_success "Redis启动成功"
    else
        log_error "Redis启动失败"
        docker-compose logs redis
        exit 1
    fi
    
    # 启动YOLO服务器
    log_info "启动YOLO服务器..."
    docker-compose up -d yolo-server
    
    # 等待YOLO服务器启动
    log_info "等待YOLO服务器启动..."
    sleep 30
    
    # 检查YOLO服务器健康状态
    if curl -f http://localhost:8000/health &> /dev/null; then
        log_success "YOLO服务器启动成功"
    else
        log_error "YOLO服务器启动失败"
        docker-compose logs yolo-server
        exit 1
    fi
    
    # 启动Nginx
    log_info "启动Nginx负载均衡器..."
    docker-compose up -d nginx
    
    # 等待Nginx启动
    sleep 5
    
    # 检查Nginx健康状态
    if curl -f http://localhost/health &> /dev/null; then
        log_success "Nginx启动成功"
    else
        log_error "Nginx启动失败"
        docker-compose logs nginx
        exit 1
    fi
}

# 启动监控服务（可选）
start_monitoring() {
    read -p "是否启动监控服务 (Prometheus + Grafana)? [y/N]: " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        log_info "启动监控服务..."
        
        # 创建Prometheus配置
        create_prometheus_config
        
        # 启动监控服务
        docker-compose up -d prometheus grafana
        
        log_success "监控服务已启动"
        log_info "Prometheus: http://localhost:9090"
        log_info "Grafana: http://localhost:3000 (admin/admin123)"
    fi
}

# 创建Prometheus配置
create_prometheus_config() {
    log_info "创建Prometheus配置..."
    
    mkdir -p config
    cat > config/prometheus.yml << EOF
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  # - "first_rules.yml"
  # - "second_rules.yml"

scrape_configs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']

  - job_name: 'yolo-server'
    static_configs:
      - targets: ['yolo-server:8000']
    metrics_path: '/metrics'
    scrape_interval: 30s
EOF
    
    log_success "Prometheus配置已创建"
}

# 性能测试
performance_test() {
    read -p "是否运行性能测试? [y/N]: " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        log_info "运行性能测试..."
        
        # 创建测试脚本
        create_test_script
        
        # 检查Python是否可用
        if command -v python3 &> /dev/null; then
            # 安装必要的Python包
            pip3 install aiohttp pillow numpy &> /dev/null || true
            
            # 运行测试
            python3 test_performance.py
            
            log_success "性能测试完成"
        else
            log_warning "Python3不可用，跳过性能测试"
        fi
    fi
}

# 创建测试脚本
create_test_script() {
    cat > test_performance.py << 'EOF'
#!/usr/bin/env python3
"""
YOLO11服务器性能测试脚本
"""

import asyncio
import aiohttp
import time
import base64
import json
import numpy as np
from PIL import Image
import io

async def create_test_image():
    """创建测试图像"""
    # 创建一个640x640的随机图像
    image = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
    pil_image = Image.fromarray(image)
    
    # 转换为base64
    buffer = io.BytesIO()
    pil_image.save(buffer, format='JPEG')
    image_data = buffer.getvalue()
    return base64.b64encode(image_data).decode('utf-8')

async def test_single_detection(session, url, image_data):
    """测试单张图像检测"""
    payload = {
        "image": image_data,
        "confidence_threshold": 0.5,
        "nms_threshold": 0.4,
        "max_detections": 100
    }
    
    start_time = time.time()
    async with session.post(f"{url}/detect", json=payload) as response:
        result = await response.json()
        processing_time = time.time() - start_time
        
        return {
            "status": response.status,
            "processing_time": processing_time,
            "success": result.get("success", False),
            "detections": len(result.get("results", []))
        }

async def test_batch_detection(session, url, image_data, batch_size=4):
    """测试批量图像检测"""
    images = [image_data] * batch_size
    
    payload = {
        "images": images,
        "confidence_threshold": 0.5,
        "nms_threshold": 0.4,
        "max_detections": 100
    }
    
    start_time = time.time()
    async with session.post(f"{url}/detect/batch", json=payload) as response:
        result = await response.json()
        processing_time = time.time() - start_time
        
        return {
            "status": response.status,
            "processing_time": processing_time,
            "success": all(r.get("success", False) for r in result),
            "batch_size": batch_size,
            "total_detections": sum(len(r.get("results", [])) for r in result)
        }

async def run_performance_test():
    """运行性能测试"""
    url = "http://localhost:8000"
    
    # 创建测试图像
    print("创建测试图像...")
    image_data = await create_test_image()
    
    # 测试参数
    concurrent_requests = 10
    total_requests = 100
    
    print(f"开始性能测试...")
    print(f"并发请求数: {concurrent_requests}")
    print(f"总请求数: {total_requests}")
    
    async with aiohttp.ClientSession() as session:
        # 单张图像检测测试
        print("\n=== 单张图像检测测试 ===")
        single_tasks = []
        for i in range(total_requests):
            task = test_single_detection(session, url, image_data)
            single_tasks.append(task)
        
        start_time = time.time()
        single_results = await asyncio.gather(*single_tasks)
        total_time = time.time() - start_time
        
        # 统计结果
        successful_requests = sum(1 for r in single_results if r["success"])
        avg_processing_time = sum(r["processing_time"] for r in single_results) / len(single_results)
        requests_per_second = total_requests / total_time
        
        print(f"总请求数: {total_requests}")
        print(f"成功请求数: {successful_requests}")
        print(f"成功率: {successful_requests/total_requests*100:.2f}%")
        print(f"总耗时: {total_time:.2f}秒")
        print(f"平均处理时间: {avg_processing_time:.3f}秒")
        print(f"请求吞吐量: {requests_per_second:.2f} 请求/秒")
        
        # 批量检测测试
        print("\n=== 批量图像检测测试 ===")
        batch_sizes = [2, 4, 8, 16]
        
        for batch_size in batch_sizes:
            print(f"\n批量大小: {batch_size}")
            
            batch_tasks = []
            for i in range(20):  # 20个批量请求
                task = test_batch_detection(session, url, image_data, batch_size)
                batch_tasks.append(task)
            
            start_time = time.time()
            batch_results = await asyncio.gather(*batch_tasks)
            total_time = time.time() - start_time
            
            successful_batches = sum(1 for r in batch_results if r["success"])
            avg_batch_time = sum(r["processing_time"] for r in batch_results) / len(batch_results)
            images_per_second = (20 * batch_size) / total_time
            
            print(f"批量请求数: 20")
            print(f"总图像数: {20 * batch_size}")
            print(f"成功批量数: {successful_batches}")
            print(f"批量成功率: {successful_batches/20*100:.2f}%")
            print(f"平均批量处理时间: {avg_batch_time:.3f}秒")
            print(f"图像处理吞吐量: {images_per_second:.2f} 图像/秒")

if __name__ == "__main__":
    asyncio.run(run_performance_test())
EOF
    
    chmod +x test_performance.py
}

# 显示部署信息
show_deployment_info() {
    log_success "🎉 YOLO11高并发云服务器部署完成！"
    echo
    echo "📋 服务信息:"
    echo "  • YOLO API服务: http://localhost:8000"
    echo "  • API文档: http://localhost:8000/docs"
    echo "  • 健康检查: http://localhost:8000/health"
    echo "  • Nginx负载均衡: http://localhost"
    echo
    echo "🔧 管理命令:"
    echo "  • 查看服务状态: docker-compose ps"
    echo "  • 查看日志: docker-compose logs -f yolo-server"
    echo "  • 重启服务: docker-compose restart yolo-server"
    echo "  • 停止服务: docker-compose down"
    echo
    echo "📊 监控服务 (如果已启动):"
    echo "  • Prometheus: http://localhost:9090"
    echo "  • Grafana: http://localhost:3000 (admin/admin123)"
    echo
    echo "🚀 快速测试:"
    echo "  curl -X GET http://localhost:8000/health"
    echo
    echo "📚 文档:"
    echo "  • API文档: ./API.md"
    echo "  • 架构文档: ./ARCHITECTURE.md"
    echo "  • 项目文档: ./README.md"
    echo
}

# 主函数
main() {
    echo "=========================================="
    echo "  YOLO11 高并发云服务器部署脚本"
    echo "  适用于: Nvidia 4090 + 16核64G内存"
    echo "  系统要求: Linux + Docker + NVIDIA GPU"
    echo "=========================================="
    echo
    
    check_requirements
    create_directories
    download_models
    create_env_file
    build_images
    start_services
    start_monitoring
    performance_test
    show_deployment_info
}

# 运行主函数
main "$@"
