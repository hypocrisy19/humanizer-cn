@echo off
rem 启动 llama-server（Vulkan 版，吃 GTX 1650）
rem 用法：tools\start_llama.bat [offload层数] [端口]
setlocal
cd /d "%~dp0"

set NGL=%1
if "%NGL%"=="" set NGL=24
set PORT=%2
if "%PORT%"=="" set PORT=8081

set MODEL=D:\iscc\humanizer\models\humanizer-12b-Q3-QAT.gguf
if not exist "%MODEL%" (
  echo [x] 没找到模型：%MODEL%
  exit /b 1
)

echo 启动 llama-server  offload=%NGL% 端口=%PORT%
llama\llama-server.exe -m "%MODEL%" --host 127.0.0.1 --port %PORT% ^
  -ngl %NGL% -c 4096 -t 8 --no-warmup -b 512 -ub 512

pause