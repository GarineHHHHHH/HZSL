@echo off
echo 正在启动代码记忆助手...
echo.

REM 检查Python是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到Python，请先安装Python。
    pause
    exit /b 1
)

REM 检查是否已安装依赖
if not exist venv (
    echo 创建虚拟环境...
    python -m venv venv
)

echo 激活虚拟环境...
call venv\Scripts\activate.bat

echo 安装依赖包...
pip install -r requirements.txt

echo.
echo 启动Flask应用...
echo 请在浏览器中访问: http://127.0.0.1:5000
echo 按 Ctrl+C 停止服务器
echo.

python app.py

pause
