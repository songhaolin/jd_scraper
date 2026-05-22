@echo off
chcp 65001 >nul
setlocal

echo ============================================
echo   生成 Mac 源码分发包
echo ============================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0make_mac_source_package.ps1"

if errorlevel 1 (
    echo [错误] Mac 源码分发包生成失败
    exit /b 1
)
endlocal
