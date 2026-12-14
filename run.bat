@echo off
setlocal
cd /d "%~dp0"
title 人味工坊 Humanizer
set PYTHONIOENCODING=utf-8

where python >nul 2>nul
if errorlevel 1 (
  echo [x] 没有找到 python，请先安装 Python 3.10+ 并加入 PATH
  pause
  exit /b 1
)

start "" /b cmd /c "timeout /t 2 >nul & start "" http://127.0.0.1:8848"
echo.
echo   人味工坊 正在启动 ...   http://127.0.0.1:8848
echo   关闭这个窗口即停止服务
echo.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8848
pause