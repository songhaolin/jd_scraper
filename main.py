#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
京东商品详情图爬取工具 - 主入口
支持单URL输入 / Excel批量导入
"""

import sys
import os
import asyncio
import argparse
from pathlib import Path

# 兼容打包后的路径
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent

sys.path.insert(0, str(BASE_DIR))

from src.runtime import configure_playwright_browsers_path, default_result_path, ensure_stdio

configure_playwright_browsers_path(BASE_DIR, getattr(sys, 'frozen', False))
ensure_stdio()

from src.scraper import JDScraper
from src.excel_handler import ExcelHandler
from src.logger import setup_logger

logger = setup_logger()


def parse_args():
    parser = argparse.ArgumentParser(
        description='商品详情图爬取 & OCR文案提取工具（支持京东/天猫）',
        formatter_class=argparse.RawTextHelpFormatter
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--url', type=str, help='单个商品URL（京东/天猫）')
    group.add_argument('--excel', type=str, help='包含URL列表的Excel文件路径')
    parser.add_argument('--url-col', type=str, default='url',
                        help='Excel中URL所在列名（默认: url）')
    parser.add_argument('--output', type=str, default=str(BASE_DIR / 'output'),
                        help='图片输出目录（默认: ./output）')
    parser.add_argument('--result', type=str, default=str(default_result_path(BASE_DIR)),
                        help='结果Excel输出路径（默认: ./result_YYYYMMDD_HHMMSS.xlsx）')
    parser.add_argument('--headless', action='store_true', default=True,
                        help='无头模式运行浏览器（默认开启）')
    parser.add_argument('--workers', type=int, default=2,
                        help='并发处理数量（默认: 2）')
    return parser.parse_args()


async def main():
    args = parse_args()

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 收集URL列表
    urls = []
    if args.url:
        urls = [args.url.strip()]
        logger.info(f"单URL模式: {args.url}")
    elif args.excel:
        excel_path = Path(args.excel)
        if not excel_path.exists():
            logger.error(f"Excel文件不存在: {args.excel}")
            sys.exit(1)
        handler = ExcelHandler()
        urls = handler.read_urls(excel_path, col_name=args.url_col)
        logger.info(f"从Excel读取到 {len(urls)} 条URL")

    if not urls:
        logger.error("未找到有效URL，退出")
        sys.exit(1)

    # 执行爬取
    scraper = JDScraper(
        output_dir=output_dir,
        headless=args.headless,
        workers=args.workers
    )

    results = await scraper.run(urls)

    # 输出结果Excel
    handler = ExcelHandler()
    result_path = Path(args.result)
    handler.write_result(results, result_path)

    logger.info(f"\n{'='*50}")
    logger.info(f"✅ 处理完成！共处理 {len(results)} 个商品")
    logger.info(f"📁 图片保存至: {output_dir}")
    logger.info(f"📊 结果Excel: {result_path}")
    logger.info(f"{'='*50}")


if __name__ == '__main__':
    asyncio.run(main())
