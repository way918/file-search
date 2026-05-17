#!/bin/bash
# =============================================================================
# 文件搜索工具 — 一体化启动脚本 (Linux / macOS)
# =============================================================================
# 用法: chmod +x start.sh && ./start.sh
# =============================================================================

set -e
ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "================================================"
echo "  文件搜索工具 — 启动中..."
echo "================================================"

# 1. 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] 未找到 python3，请先安装 Python 3.10+"
    exit 1
fi
echo "[OK] Python: $(python3 --version)"

# 2. 检查 Node.js
if ! command -v node &> /dev/null; then
    echo "[ERROR] 未找到 node，请先安装 Node.js 18+"
    exit 1
fi
echo "[OK] Node.js: $(node --version)"

# 3. 安装后端依赖
echo ""
echo "[1/4] 安装后端依赖..."
cd "$ROOT_DIR/backend"
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi
source venv/bin/activate
pip install -q -r requirements.txt
echo "[OK] 后端依赖已安装"

# 4. 安装前端依赖
echo ""
echo "[2/4] 安装前端依赖..."
cd "$ROOT_DIR/frontend"
npm install --silent
echo "[OK] 前端依赖已安装"

# 5. 复制示例文件（如果 data/files 为空）
echo ""
echo "[3/4] 准备测试文件..."
cd "$ROOT_DIR"
if [ ! "$(ls -A data/files 2>/dev/null)" ]; then
    echo "创建示例文件..."
    echo "这是一份项目开发规范文档。编码规范：使用 ESLint + Prettier。" > "data/files/开发规范.txt"
    # 使用 printf 以便正确处理换行符
    printf "# 项目架构设计\n\n## 技术栈\n- 前端: React + TypeScript\n- 后端: FastAPI\n- 数据库: PostgreSQL\n" > "data/files/技术架构文档.md"
    echo "2024年度安全生产培训材料：消防安全、用电安全、化学品管理。" > "data/files/安全生产培训2024.txt"
    echo "公司劳动合同范本 - 适用于全职员工。" > "data/files/劳动合同模板.txt"
    echo "员工手册：考勤制度、请假流程、绩效考核。" > "data/files/员工手册.txt"
    echo "[OK] 示例文件已创建"
else
    echo "[OK] 文件目录非空，跳过"
fi

# 6. 启动服务
echo ""
echo "[4/4] 启动服务..."
cd "$ROOT_DIR"

# 后台启动后端
echo "启动后端 (port 8080)..."
cd "$ROOT_DIR/backend"
source venv/bin/activate
python run.py &
BACKEND_PID=$!

# 等待后端就绪
sleep 2

# 启动前端
echo "启动前端 (port 3000)..."
cd "$ROOT_DIR/frontend"
npm run dev &
FRONTEND_PID=$!

echo ""
echo "================================================"
echo "  ✅ 服务已启动!"
echo "  前端: http://localhost:3000"
echo "  后端: http://localhost:8080"
echo "  API文档: http://localhost:8080/docs"
echo ""
echo "  登录账号: admin / admin123"
echo "================================================"
echo ""
echo "按 Ctrl+C 停止所有服务"

# 处理退出信号
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit 0" SIGINT SIGTERM

wait
