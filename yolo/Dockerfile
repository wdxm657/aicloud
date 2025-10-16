# YOLO11 高并发云服务器 Dockerfile
# 支持Ubuntu 24.04 LTS
FROM nvidia/cuda:12.1-devel-ubuntu24.04

# 设置环境变量
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV CUDA_VISIBLE_DEVICES=0

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-dev \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    libglib2.0-0 \
    libgtk-3-0 \
    libavcodec-dev \
    libavformat-dev \
    libswscale-dev \
    libv4l-dev \
    libxvidcore-dev \
    libx264-dev \
    libjpeg-dev \
    libpng-dev \
    libtiff-dev \
    libatlas-base-dev \
    gfortran \
    wget \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# 创建符号链接
RUN ln -s /usr/bin/python3 /usr/bin/python

# 升级pip
RUN python -m pip install --upgrade pip

# 安装PyTorch (CUDA 12.1)
RUN pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# 安装其他Python依赖
RUN pip install \
    ultralytics \
    fastapi \
    uvicorn[standard] \
    redis \
    numpy \
    opencv-python \
    pillow \
    pydantic \
    python-multipart \
    aiofiles \
    python-jose[cryptography] \
    passlib[bcrypt] \
    python-dotenv

# 复制应用代码
COPY src/ /app/src/
COPY requirements.txt /app/

# 安装应用依赖
RUN pip install -r requirements.txt

# 创建必要的目录
RUN mkdir -p /app/models /app/logs /app/uploads /app/cache

# 下载YOLO11模型
RUN cd /app/models && \
    wget https://github.com/ultralytics/assets/releases/download/v8.2.0/yolo11n.pt && \
    wget https://github.com/ultralytics/assets/releases/download/v8.2.0/yolo11s.pt && \
    wget https://github.com/ultralytics/assets/releases/download/v8.2.0/yolo11m.pt && \
    wget https://github.com/ultralytics/assets/releases/download/v8.2.0/yolo11l.pt && \
    wget https://github.com/ultralytics/assets/releases/download/v8.2.0/yolo11x.pt

# 设置权限
RUN chmod -R 755 /app

# 暴露端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 启动命令
CMD ["python", "-m", "uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
