# -*- coding: utf-8 -*-
"""Trace Tmall network requests related to detail descriptions."""

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.async_api import async_playwright
from src.runtime import configure_playwright_browsers_path

DEFAULT_URL = "https://detail.tmall.com/item.htm?id=1044473316658"
USER_DATA_DIR = ROOT / ".playwright_tmall_profile"
KEYWORDS = ("desc", "detail", "mtop", "detailskip", "imgextra", "alicdn")


async def main():
    url = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_URL
    configure_playwright_browsers_path(ROOT, False)
    seen = set()

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(USER_DATA_DIR),
            headless=False,
            viewport={"width": 1920, "height": 1080},
            locale="zh-CN",
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = context.pages[0] if context.pages else await context.new_page()

        async def on_response(response):
            request_url = response.url
            lower = request_url.lower()
            if not any(keyword in lower for keyword in KEYWORDS):
                return
            if request_url in seen:
                return
            seen.add(request_url)
            try:
                content_type = response.headers.get("content-type", "")
                text = await response.text() if "text" in content_type or "json" in content_type or "javascript" in content_type else ""
            except Exception:
                content_type = response.headers.get("content-type", "")
                text = ""
            print("\n--- RESPONSE", response.status, content_type)
            print(request_url)
            if text:
                print(text[:500].replace("\n", " "))

        page.on("response", on_response)
        print(f"打开: {url}")
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        print("请在浏览器里滚动到图文详情区域；必要时完成安全验证。脚本监听 120 秒...")
        await page.wait_for_timeout(120000)
        await context.close()


if __name__ == "__main__":
    asyncio.run(main())
