# 贡献指南

感谢您对YOLO11高并发云服务器项目的关注！本文档将指导您如何为项目做出贡献。

## 📋 开发环境设置

### 1. 克隆项目

```bash
git clone <repository-url>
cd yolo-server
```

### 2. 设置开发环境

```bash
# 安装开发依赖
make dev-install

# 或者手动安装
pip install -r requirements-dev.in
pre-commit install
```

### 3. 验证环境

```bash
# 运行代码质量检查
make quality

# 运行测试
make test
```

## 🔧 开发规范

### 代码风格

我们遵循以下代码规范：

- **Python**: Google Python Style Guide
- **格式化**: Black + isort
- **类型检查**: mypy
- **代码检查**: flake8 + pylint
- **安全扫描**: bandit

### 提交规范

使用 [Conventional Commits](https://www.conventionalcommits.org/) 规范：

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

类型包括：
- `feat`: 新功能
- `fix`: 修复bug
- `docs`: 文档更新
- `style`: 代码格式调整
- `refactor`: 代码重构
- `test`: 测试相关
- `chore`: 构建过程或辅助工具的变动

示例：
```
feat(api): add batch detection endpoint

Add support for batch image detection to improve throughput.
Includes rate limiting and error handling.

Closes #123
```

## 🧪 测试

### 运行测试

```bash
# 运行所有测试
make test

# 运行单元测试
make test-unit

# 运行集成测试
make test-integration

# 运行特定测试
pytest tests/unit/test_main.py -v
```

### 测试覆盖率

```bash
# 生成覆盖率报告
pytest --cov=src --cov-report=html
```

目标覆盖率：> 80%

## 📝 文档

### 代码文档

- 使用Google风格的docstring
- 为所有公共函数和类添加文档
- 包含类型注解

示例：
```python
def detect_objects(
    image: np.ndarray,
    confidence_threshold: float = 0.5,
) -> List[Dict[str, Any]]:
    """检测图像中的目标对象.

    Args:
        image: 输入图像数组，形状为(H, W, C)
        confidence_threshold: 置信度阈值，范围[0.0, 1.0]

    Returns:
        检测结果列表，每个结果包含class_id、class_name、confidence和bbox

    Raises:
        ValueError: 当图像格式无效时
        RuntimeError: 当模型推理失败时
    """
```

### API文档

- 更新API.md文档
- 添加新的端点说明
- 包含请求/响应示例

## 🚀 部署

### 本地开发

```bash
# 启动开发环境
make start

# 查看日志
make logs

# 健康检查
make health
```

### 生产部署

```bash
# 完整部署
make deploy

# 快速部署
make deploy-quick
```

## 🔍 代码审查

### 提交PR前检查

```bash
# 运行完整的代码质量检查
make quality

# 运行安全扫描
make security

# 更新依赖
make update-deps
```

### PR要求

1. **代码质量**: 通过所有linting检查
2. **测试覆盖**: 新代码有对应的测试
3. **文档更新**: 更新相关文档
4. **向后兼容**: 不破坏现有API
5. **性能影响**: 考虑性能影响

### 审查清单

- [ ] 代码遵循项目规范
- [ ] 测试覆盖率满足要求
- [ ] 文档已更新
- [ ] 无安全漏洞
- [ ] 性能测试通过
- [ ] 向后兼容性检查

## 🐛 问题报告

### Bug报告

使用GitHub Issues报告bug，包含：

1. **环境信息**
   - 操作系统版本
   - Python版本
   - 依赖版本

2. **复现步骤**
   - 详细的操作步骤
   - 预期结果
   - 实际结果

3. **日志信息**
   - 错误日志
   - 相关配置

### 功能请求

1. **问题描述**: 清楚描述需要解决的问题
2. **解决方案**: 提出具体的解决方案
3. **替代方案**: 考虑其他可能的解决方案
4. **附加信息**: 相关的上下文信息

## 📞 获取帮助

- **文档**: 查看项目文档
- **Issues**: 在GitHub Issues中搜索相关问题
- **讨论**: 使用GitHub Discussions进行讨论

## 📄 许可证

贡献代码即表示您同意将代码以MIT许可证发布。

## 🙏 致谢

感谢所有为项目做出贡献的开发者！
