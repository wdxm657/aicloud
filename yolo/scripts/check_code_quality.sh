#!/bin/bash

# 代码质量检查脚本
# 遵循阿里云和Google代码规范

set -e

echo "🔍 开始代码质量检查..."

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

# 检查Python环境
check_python_env() {
    log_info "检查Python环境..."
    
    if ! command -v python3 &> /dev/null; then
        log_error "Python3未安装"
        exit 1
    fi
    
    python_version=$(python3 --version | cut -d' ' -f2)
    log_success "Python版本: $python_version"
    
    if ! command -v pip3 &> /dev/null; then
        log_error "pip3未安装"
        exit 1
    fi
}

# 安装依赖
install_dependencies() {
    log_info "安装代码质量检查依赖..."
    
    pip3 install -q black isort flake8 mypy pylint bandit pytest pre-commit
    log_success "依赖安装完成"
}

# 代码格式化检查
check_formatting() {
    log_info "检查代码格式化..."
    
    # 检查Black格式化
    if black --check src/ tests/; then
        log_success "Black格式化检查通过"
    else
        log_warning "Black格式化检查失败，运行 'black src/ tests/' 修复"
    fi
    
    # 检查isort导入排序
    if isort --check-only src/ tests/; then
        log_success "isort导入排序检查通过"
    else
        log_warning "isort导入排序检查失败，运行 'isort src/ tests/' 修复"
    fi
}

# 代码风格检查
check_style() {
    log_info "检查代码风格..."
    
    # flake8检查
    if flake8 src/ tests/; then
        log_success "flake8代码风格检查通过"
    else
        log_error "flake8代码风格检查失败"
        return 1
    fi
    
    # pylint检查
    if pylint src/ --disable=C0114,C0116; then
        log_success "pylint代码质量检查通过"
    else
        log_warning "pylint代码质量检查有警告"
    fi
}

# 类型检查
check_types() {
    log_info "检查类型注解..."
    
    if mypy src/ --ignore-missing-imports; then
        log_success "mypy类型检查通过"
    else
        log_warning "mypy类型检查有警告"
    fi
}

# 安全扫描
check_security() {
    log_info "进行安全扫描..."
    
    if bandit -r src/ -f json -o bandit-report.json; then
        log_success "bandit安全扫描通过"
    else
        log_warning "bandit安全扫描发现问题，查看 bandit-report.json"
    fi
}

# 运行测试
run_tests() {
    log_info "运行测试..."
    
    if pytest tests/ -v --tb=short; then
        log_success "测试通过"
    else
        log_error "测试失败"
        return 1
    fi
}

# 生成报告
generate_report() {
    log_info "生成代码质量报告..."
    
    # 创建报告目录
    mkdir -p reports
    
    # 生成覆盖率报告
    if command -v pytest &> /dev/null; then
        pytest --cov=src --cov-report=html:reports/coverage_html --cov-report=xml:reports/coverage.xml
        log_success "覆盖率报告已生成: reports/coverage_html/index.html"
    fi
    
    # 生成代码复杂度报告
    if command -v radon &> /dev/null; then
        radon cc src/ -a -o reports/complexity.txt
        log_success "代码复杂度报告已生成: reports/complexity.txt"
    fi
}

# 主函数
main() {
    echo "=========================================="
    echo "  YOLO11 代码质量检查工具"
    echo "  遵循阿里云和Google代码规范"
    echo "=========================================="
    echo
    
    check_python_env
    install_dependencies
    
    # 运行检查
    local failed=0
    
    check_formatting || failed=1
    check_style || failed=1
    check_types || failed=1
    check_security || failed=1
    run_tests || failed=1
    
    generate_report
    
    echo
    if [ $failed -eq 0 ]; then
        log_success "🎉 所有代码质量检查通过！"
        echo
        echo "📊 报告位置:"
        echo "  • 覆盖率报告: reports/coverage_html/index.html"
        echo "  • 安全扫描: bandit-report.json"
        echo "  • 代码复杂度: reports/complexity.txt"
    else
        log_error "❌ 代码质量检查失败，请修复问题后重试"
        exit 1
    fi
}

# 运行主函数
main "$@"
