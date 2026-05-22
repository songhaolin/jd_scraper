# -*- coding: utf-8 -*-
"""Manual Tmall detail-image verification helper.

Usage:
    python tools/verify_tmall_detail.py "https://detail.tmall.com/item.htm?id=1044473316658"

The script opens a visible persistent browser. If Tmall asks for login or safety
verification, finish it manually in the browser, then return to the terminal and
press Enter. The script prints the extracted detail-image URLs without running
OCR or writing Excel.
"""

import asyncio
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.async_api import async_playwright

from src.runtime import configure_playwright_browsers_path
from src.scraper import JDScraper, UA_POOL, extract_product_id


DEFAULT_URL = "https://detail.tmall.com/item.htm?id=1044473316658"
USER_DATA_DIR = ROOT / ".playwright_tmall_profile"


async def main():
    url = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_URL
    product_id = extract_product_id(url) or "unknown"

    configure_playwright_browsers_path(ROOT, False)
    scraper = JDScraper(ROOT / "output_tmall_verify", headless=False, workers=1)

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(USER_DATA_DIR),
            headless=False,
            viewport={"width": 1920, "height": 1080},
            locale="zh-CN",
            user_agent=random.choice(UA_POOL),
            extra_http_headers={
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Referer": "https://www.tmall.com/",
            },
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
            ],
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            window.chrome = {runtime: {}};
        """)

        print(f"打开天猫页面: {url}")
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        print("如果出现登录/滑块/安全验证，请在浏览器中处理。")
        print("处理完成并确认页面已回到商品页后，在此终端按 Enter 继续提取详情图。")
        await asyncio.to_thread(input)

        print(f"当前URL: {page.url}")
        print(f"页面标题: {await page.title()}")
        if await scraper._is_tmall_blocked_page(page):
            print("结果: 当前仍是登录/安全验证页，无法验证详情图提取。")
            await context.close()
            return

        product_name = await scraper._get_tmall_product_name(page, product_id)
        image_urls = await scraper._get_tmall_detail_images(page)

        print(f"商品ID: {product_id}")
        print(f"商品名: {product_name}")
        print(f"详情图数量: {len(image_urls)}")
        for idx, image_url in enumerate(image_urls, start=1):
            print(f"{idx:02d}. {image_url}")

        await context.close()


if __name__ == "__main__":
    asyncio.run(main())
