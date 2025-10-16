#!/bin/bash

# YOLO11 高并发云服务器快速启动脚本
# 适用于Linux系统

set -e

echo "🚀 启动YOLO11高并发云服务器..."

# 颜色定义
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

# 检查Docker是否运行
if ! docker ps &> /dev/null; then
    echo "❌ Docker未运行，请先启动Docker服务"
    echo "启动命令: sudo systemctl start docker"
    exit 1
fi

# 检查Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose未安装"
    exit 1
fi

# 检查环境配置文件
if [ ! -f ".env" ]; then
    log_info "创建环境配置文件..."
    cp env.example .env
    log_success "环境配置文件已创建"
fi

# 创建必要的目录
log_info "创建必要的目录..."
mkdir -p models logs uploads cache config/ssl config/grafana

# 启动服务
log_info "启动YOLO11服务..."
docker-compose up -d

# 等待服务启动
log_info "等待服务启动..."
sleep 30

# 检查服务状态
log_info "检查服务状态..."
docker-compose ps

# 健康检查
log_info "执行健康检查..."
if curl -f http://localhost:8000/health &> /dev/null; then
    log_success "🎉 YOLO11服务启动成功！"
    echo
    echo "📋 服务信息:"
    echo "  • YOLO API服务: http://localhost:8000"
    echo "  • API文档: http://localhost:8000/docs"
    echo "  • 健康检查: http://localhost:8000/health"
    echo "  • Nginx负载均衡: http://localhost"
    echo
    echo "🔧 管理命令:"
    echo "  • 查看日志: docker-compose logs -f yolo-server"
    echo "  • 重启服务: docker-compose restart yolo-server"
    echo "  • 停止服务: docker-compose down"
    echo
    echo "📚 文档:"
    echo "  • API文档: ./API.md"
    echo "  • 架构文档: ./ARCHITECTURE.md"
    echo
else
    echo "❌ 服务启动失败，请检查日志"
    echo "查看日志: docker-compose logs yolo-server"
    exit 1
fi
