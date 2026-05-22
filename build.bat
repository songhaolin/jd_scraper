@echo off
chcp 65001 >nul
set APP_NAME=product_detail_image_ocr_tool
set DIST_DIR=dist\%APP_NAME%
set ZIP_NAME=%APP_NAME%.zip

echo ============================================
echo   Product Detail Image OCR Tool - Build Script
echo ============================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.9+ is required.
    pause
    exit /b 1
)

echo [1/6] Installing dependencies...
pip install -r requirements.txt -q
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

echo [2/6] Installing Playwright Chromium...
playwright install chromium
if errorlevel 1 (
    echo [WARN] Playwright install failed. You may run: playwright install chromium
)

echo [3/6] Cleaning previous build...
if exist "%DIST_DIR%" rmdir /s /q "%DIST_DIR%"
if exist "build" rmdir /s /q "build"
if exist "%ZIP_NAME%" del /q "%ZIP_NAME%"

echo [4/6] Running PyInstaller...
pyinstaller jd_scraper.spec --clean --noconfirm
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    pause
    exit /b 1
)

echo [5/6] Copying Playwright browsers...
set PLAYWRIGHT_BROWSERS=%USERPROFILE%\AppData\Local\ms-playwright
if exist "%PLAYWRIGHT_BROWSERS%" (
    xcopy /E /I /Q "%PLAYWRIGHT_BROWSERS%" "%DIST_DIR%\ms-playwright"
    echo     Playwright browsers copied.
) else (
    echo     [WARN] Playwright browser folder not found.
)

echo [6/6] Creating release zip...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path 'dist\%APP_NAME%' -DestinationPath '%ZIP_NAME%' -Force"
if errorlevel 1 (
    echo [ERROR] Failed to create release zip.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   Build complete!
echo   Output: %DIST_DIR%\
echo   Zip: %ZIP_NAME%
echo   Executable: %APP_NAME%.exe
echo ============================================
pause
