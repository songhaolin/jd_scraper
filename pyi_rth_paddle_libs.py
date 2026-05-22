import os
import sys


base_dir = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
paddle_libs = os.path.join(base_dir, "paddle", "libs")
paddleocr_pkg = os.path.join(base_dir, "paddleocr")

if os.path.isdir(paddle_libs):
    if hasattr(os, "add_dll_directory"):
        os.add_dll_directory(paddle_libs)
    os.environ["PATH"] = paddle_libs + os.pathsep + os.environ.get("PATH", "")

# PaddleOCR 2.x imports ppocr/tools/ppstructure as top-level modules.
if os.path.isdir(paddleocr_pkg) and paddleocr_pkg not in sys.path:
    sys.path.insert(0, paddleocr_pkg)
