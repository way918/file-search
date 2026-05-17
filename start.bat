@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

set ROOT_DIR=%~dp0
set ROOT_DIR=%ROOT_DIR:~0,-1%

echo ================================================
echo   文件搜索工具 — 启动中...
echo ================================================
echo.

REM =============================================================================
REM 1. 查找可用的 Python（依次尝试 py, python3, python）
REM =============================================================================
set PYTHON_CMD=

for %%p in (py python3 python) do (
    %%p --version >nul 2>nul
    if !errorlevel! equ 0 (
        set PYTHON_CMD=%%p
        goto :python_found
    )
)

:python_found
if "%PYTHON_CMD%"=="" (
    echo [ERROR] 未找到可用的 Python！
    echo.
    echo 请先安装 Python 3.10 或更新版本：
    echo   1. 打开 https://www.python.org/downloads/
    echo   2. 下载并运行安装程序
    echo   3. ⚠️ 务必勾选 "Add Python to PATH"
    echo   4. 安装完成后重启电脑
    echo.
    echo 如果已安装但仍报错，请尝试：
    echo   按 Win+R，输入 cmd 回车，然后输入 py --version
    echo   如果有版本号输出，说明 Python 正常，请联系管理员。
    echo.
    pause
    exit /b 1
)

echo [检测] Python 命令: %PYTHON_CMD%
%PYTHON_CMD% --version
echo [OK] Python 已就绪
echo.

REM =============================================================================
REM 2. 检查 Node.js
REM =============================================================================
node --version >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] 未找到 Node.js！
    echo.
    echo 请先安装 Node.js 18 或更新版本：
    echo   1. 打开 https://nodejs.org/
    echo   2. 下载 LTS 版本（左边绿色按钮）
    echo   3. 运行安装程序，一路 Next
    echo   4. 安装完成后重启电脑
    echo.
    pause
    exit /b 1
)

node --version
echo [OK] Node.js 已就绪
echo.

REM =============================================================================
REM 3. 安装后端依赖
REM =============================================================================
echo [1/4] 安装后端依赖...
cd /d "%ROOT_DIR%\backend"

if not exist "venv" (
    echo 创建 Python 虚拟环境...
    %PYTHON_CMD% -m venv venv
    if !errorlevel! neq 0 (
        echo.
        echo [ERROR] 虚拟环境创建失败！
        echo.
        echo 常见原因和解决方法：
        echo   1. Python 来自 Microsoft Store — 请到 python.org 重新安装
        echo   2. 防病毒软件拦截 — 临时关闭后再试
        echo   3. 路径包含空格或中文 — 把项目移到不含中文的路径
        echo.
        pause
        exit /b 1
    )
    echo [OK] 虚拟环境已创建
)

if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] 虚拟环境不完整，正在重建...
    rmdir /s /q venv
    %PYTHON_CMD% -m venv venv
    if !errorlevel! neq 0 (
        echo [ERROR] 重建失败，请检查 Python 安装
        pause
        exit /b 1
    )
)

call venv\Scripts\activate.bat
if !errorlevel! neq 0 (
    echo [ERROR] 虚拟环境激活失败
    pause
    exit /b 1
)

echo 安装 Python 依赖包（首次约 1-3 分钟）...
pip install -q -r requirements.txt
if !errorlevel! neq 0 (
    echo.
    echo [ERROR] Python 依赖安装失败！
    echo 请检查网络连接，或尝试手动运行：
    echo   cd backend
    echo   venv\Scripts\activate
    echo   pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)
echo [OK] 后端依赖已安装
echo.

REM =============================================================================
REM 4. 安装前端依赖
REM =============================================================================
echo [2/4] 安装前端依赖...
cd /d "%ROOT_DIR%\frontend"

if exist "node_modules" (
    echo [OK] 前端依赖已存在，跳过安装
) else (
    echo 安装 npm 包（首次约 1-3 分钟）...
    call npm install
    if !errorlevel! neq 0 (
        echo.
        echo [ERROR] 前端依赖安装失败！
        echo 请检查网络连接，或尝试手动运行：
        echo   cd frontend
        echo   npm install
        echo.
        pause
        exit /b 1
    )
    echo [OK] 前端依赖已安装
)
echo.

REM =============================================================================
REM 5. 准备测试文件
REM =============================================================================
echo [3/4] 准备测试文件...
cd /d "%ROOT_DIR%"

REM 确保 data/files 目录存在
if not exist "data" mkdir "data"
if not exist "data\files" mkdir "data\files"

REM 检查目录是否为空（忽略隐藏文件）
set HAS_FILES=0
for /f "tokens=*" %%f in ('dir /a-d /b "data\files" 2^>nul') do set HAS_FILES=1

if !HAS_FILES! equ 0 (
    echo 创建示例文件...
    echo 这是一份项目开发规范文档。编码规范：使用 ESLint + Prettier。 > "data\files\开发规范.txt"
    echo # 项目架构设计 > "data\files\技术架构文档.md"
    echo ## 技术栈 >> "data\files\技术架构文档.md"
    echo - 前端: React + TypeScript >> "data\files\技术架构文档.md"
    echo - 后端: FastAPI >> "data\files\技术架构文档.md"
    echo - 数据库: PostgreSQL >> "data\files\技术架构文档.md"
    echo 2024年度安全生产培训材料：消防安全、用电安全、化学品管理。 > "data\files\安全生产培训2024.txt"
    echo 公司劳动合同范本 - 适用于全职员工。 > "data\files\劳动合同模板.txt"
    echo 员工手册：考勤制度、请假流程、绩效考核。 > "data\files\员工手册.txt"
    echo [OK] 示例文件已创建
) else (
    echo [OK] 文件目录非空，跳过
)
echo.

REM =============================================================================
REM 6. 检查配置文件
REM =============================================================================
if not exist "config.yaml" (
    echo [ERROR] 找不到 config.yaml 配置文件！
    pause
    exit /b 1
)
echo [OK] 配置文件已就绪
echo.

REM =============================================================================
REM 7. 启动服务
REM =============================================================================
echo [4/4] 启动服务...

echo 启动后端服务 ^(端口 8080^)...
REM 注意：从项目根目录启动，确保相对路径（数据库、文件存储）解析正确
start "文件搜索-后端" cmd /k "cd /d "%ROOT_DIR%" && backend\venv\Scripts\activate.bat && python backend\run.py"

REM 等待后端就绪
echo 等待后端启动 ^(约 3 秒^)...
timeout /t 3 /nobreak >nul

echo 启动前端服务 ^(端口 3000^)...
cd /d "%ROOT_DIR%\frontend"
start "文件搜索-前端" cmd /k "cd /d "%ROOT_DIR%\frontend" && npm run dev"

echo.
echo ================================================
echo   ✅ 服务已启动！
echo.
echo   前端页面:  http://localhost:3000
echo   后端 API:  http://localhost:8080
echo   API 文档:  http://localhost:8080/docs
echo.
echo   登录账号:  admin
echo   登录密码:  admin123
echo.
echo   ⚠️ 首次使用请先修改密码！
echo ================================================
echo.
echo 按任意键关闭此窗口（不影响后端和前端运行）
pause
