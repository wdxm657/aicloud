# Makefile for YOLO11 High Concurrency Server
# 遵循阿里云和Google代码规范

.PHONY: help install dev-install format lint test clean build deploy start stop logs

# 默认目标
help: ## 显示帮助信息
	@echo "YOLO11 高并发云服务器 - 可用命令:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# 安装依赖
install: ## 安装生产环境依赖
	pip install -r requirements.txt

dev-install: ## 安装开发环境依赖
	pip install -r requirements.txt
	pip install pre-commit
	pre-commit install

# 代码格式化
format: ## 格式化代码
	black src/ tests/
	isort src/ tests/
	autopep8 --in-place --recursive --aggressive --aggressive src/ tests/

# 代码检查
lint: ## 运行代码检查
	flake8 src/ tests/
	mypy src/
	bandit -r src/ -f json -o bandit-report.json
	pylint src/

# 运行测试
test: ## 运行测试
	pytest tests/ -v --cov=src --cov-report=html --cov-report=term-missing

test-unit: ## 运行单元测试
	pytest tests/unit/ -v -m "not integration"

test-integration: ## 运行集成测试
	pytest tests/integration/ -v -m "integration"

# 清理
clean: ## 清理临时文件
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf build/
	rm -rf dist/
	rm -rf .pytest_cache/
	rm -rf .coverage
	rm -rf htmlcov/
	rm -rf bandit-report.json

# 构建
build: ## 构建Docker镜像
	docker build -t yolo-server:latest .

build-no-cache: ## 构建Docker镜像（不使用缓存）
	docker build --no-cache -t yolo-server:latest .

# 部署
deploy: ## 部署服务
	chmod +x deploy.sh
	./deploy.sh

deploy-quick: ## 快速部署（跳过测试）
	chmod +x start.sh
	./start.sh

# 服务管理
start: ## 启动服务
	docker-compose up -d

stop: ## 停止服务
	docker-compose down

restart: ## 重启服务
	docker-compose restart

logs: ## 查看日志
	docker-compose logs -f yolo-server

logs-all: ## 查看所有服务日志
	docker-compose logs -f

# 健康检查
health: ## 检查服务健康状态
	curl -f http://localhost:8000/health

status: ## 查看服务状态
	docker-compose ps

# 性能测试
perf-test: ## 运行性能测试
	python test_performance.py

# 代码质量检查
quality: format lint test ## 运行完整的代码质量检查

# 安全扫描
security: ## 运行安全扫描
	bandit -r src/ -f json -o bandit-report.json
	safety check

# 依赖更新
update-deps: ## 更新依赖
	pip-compile requirements.in
	pip-compile requirements-dev.in

# 文档生成
docs: ## 生成文档
	sphinx-build -b html docs/ docs/_build/html

# 数据库迁移
migrate: ## 运行数据库迁移
	alembic upgrade head

# 备份
backup: ## 备份数据
	docker-compose exec redis redis-cli BGSAVE
	docker cp yolo-redis:/data/dump.rdb ./backup/

# 监控
monitor: ## 启动监控服务
	docker-compose up -d prometheus grafana

# 开发环境
dev: dev-install ## 设置开发环境
	pre-commit install
	@echo "开发环境设置完成！"
	@echo "运行 'make format' 格式化代码"
	@echo "运行 'make lint' 检查代码"
	@echo "运行 'make test' 运行测试"

# 生产环境
prod: install build deploy ## 部署到生产环境
	@echo "生产环境部署完成！"
