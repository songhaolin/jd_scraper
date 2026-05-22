# -*- coding: utf-8 -*-
import logging
import sys
from pathlib import Path
from datetime import datetime


def setup_logger(name='jd_scraper', log_dir=None):
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    fmt = logging.Formatter(
        '[%(asctime)s] %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # 控制台：打包 windowed 时 stdout/stderr 可能为空或编码不支持 emoji。
    # 这里用安全 handler，避免控制台输出异常影响其他 handler（文件日志/GUI 日志）。
    class SafeStreamHandler(logging.StreamHandler):
        def handleError(self, record):
            pass

    stream = getattr(sys, 'stdout', None) or getattr(sys, 'stderr', None)
    if stream is not None:
        ch = SafeStreamHandler(stream)
        ch.setLevel(logging.INFO)
        ch.setFormatter(fmt)
        logger.addHandler(ch)

    # 文件
    if log_dir is None:
        if getattr(sys, 'frozen', False):
            log_dir = Path(sys.executable).parent / 'logs'
        else:
            log_dir = Path(__file__).parent.parent / 'logs'
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    # 使用 utf-8-sig，便于 Windows 记事本/Excel 等工具自动识别中文编码。
    fh = logging.FileHandler(log_file, encoding='utf-8-sig')
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    return logger
