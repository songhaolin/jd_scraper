#!/bin/bash
set -euo pipefail

APP_DISPLAY_NAME="京东详情图爬取工具"
PYTHON_PKG_URL="https://www.python.org/ftp/python/3.12.7/python-3.12.7-macos11.pkg"

cd "$(dirname "$0")"
PROJECT_DIR="$(pwd)"

echo "============================================"
echo "  ${APP_DISPLAY_NAME} - Mac 首次安装"
echo "============================================"
echo

if [[ "$(uname)" != "Darwin" ]]; then
  echo "错误：此脚本只能在 macOS 上运行。"
  exit 1
fi

find_python() {
  if command -v python3 >/dev/null 2>&1; then
    python3 - <<'PY'
import sys
raise SystemExit(0 if sys.version_info >= (3, 10) else 1)
PY
    if [[ $? -eq 0 ]]; then
      command -v python3
      return 0
    fi
  fi
  return 1
}

PYTHON_BIN=""
if PYTHON_BIN="$(find_python)"; then
  echo "检测到 Python: ${PYTHON_BIN}"
else
  echo "未检测到 Python 3.10+。"
  echo "将下载并打开官方 Python 安装包。安装过程中 macOS 可能要求输入开机密码。"
  echo
  read -r -p "按回车继续，或按 Ctrl+C 取消..."
  TMP_PKG="/tmp/python-installer-$$.pkg"
  echo "正在下载 Python 安装包..."
  curl -L "${PYTHON_PKG_URL}" -o "${TMP_PKG}"
  echo "正在打开安装器，请按安装器提示完成安装..."
  open "${TMP_PKG}"
  echo
  read -r -p "Python 安装完成后，按回车继续..."
  if PYTHON_BIN="$(find_python)"; then
    echo "Python 安装完成: ${PYTHON_BIN}"
  else
    echo "错误：仍未检测到 Python 3.10+。请安装 Python 后重新运行此脚本。"
    exit 1
  fi
fi

echo
echo "[1/5] 创建本地虚拟环境..."
"${PYTHON_BIN}" -m venv "${PROJECT_DIR}/.venv"

source "${PROJECT_DIR}/.venv/bin/activate"

echo
echo "[2/5] 升级 pip / setuptools / wheel..."
python -m pip install --upgrade pip setuptools wheel

echo
echo "[3/5] 安装项目依赖..."
python -m pip install -r requirements.txt

echo
echo "[4/5] 安装 Playwright Chromium..."
python -m playwright install chromium

echo
echo "[5/5] 创建桌面 App 启动器..."
chmod +x "${PROJECT_DIR}/run_mac.command"

APP_DIR="${HOME}/Desktop/${APP_DISPLAY_NAME}.app"
rm -rf "${APP_DIR}"
mkdir -p "${APP_DIR}/Contents/MacOS"
mkdir -p "${APP_DIR}/Contents/Resources"

cat > "${APP_DIR}/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>${APP_DISPLAY_NAME}</string>
  <key>CFBundleDisplayName</key>
  <string>${APP_DISPLAY_NAME}</string>
  <key>CFBundleIdentifier</key>
  <string>local.jd-scraper.launcher</string>
  <key>CFBundleVersion</key>
  <string>1.0</string>
  <key>CFBundleShortVersionString</key>
  <string>1.0</string>
  <key>CFBundleExecutable</key>
  <string>launcher</string>
  <key>LSMinimumSystemVersion</key>
  <string>10.15</string>
  <key>NSHighResolutionCapable</key>
  <true/>
</dict>
</plist>
EOF

cat > "${APP_DIR}/Contents/MacOS/launcher" <<EOF
#!/bin/bash
cd "${PROJECT_DIR}"
exec "${PROJECT_DIR}/run_mac.command"
EOF
chmod +x "${APP_DIR}/Contents/MacOS/launcher"

echo
echo "============================================"
echo "安装完成。"
echo
echo "以后可以双击桌面上的："
echo "  ${APP_DISPLAY_NAME}.app"
echo
echo "如果 macOS 提示无法打开，请右键该 App，选择“打开”。"
echo "============================================"
echo
read -r -p "按回车关闭窗口..."
