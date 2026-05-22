#!/bin/bash
set -euo pipefail

APP_DISPLAY_NAME="京东详情图爬取工具"

cd "$(dirname "$0")"
PROJECT_DIR="$(pwd)"

if [[ "$(uname)" != "Darwin" ]]; then
  echo "错误：此脚本只能在 macOS 上运行。"
  read -r -p "按回车关闭窗口..."
  exit 1
fi

if [[ ! -f "${PROJECT_DIR}/.venv/bin/activate" ]]; then
  echo "尚未完成首次安装。"
  echo "请先运行 install_mac.command。"
  read -r -p "按回车关闭窗口..."
  exit 1
fi

source "${PROJECT_DIR}/.venv/bin/activate"

export PYTHONIOENCODING=utf-8
export PYTHONUTF8=1

echo "正在启动 ${APP_DISPLAY_NAME}..."
python gui.py
