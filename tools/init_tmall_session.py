# -*- coding: utf-8 -*-
"""Open a persistent Tmall browser session for manual authorization.

Run this script when you want to initialize or refresh the Tmall browser
profile used by the scraper. It opens a visible browser with a persistent
profile directory so you can manually complete any login or captcha challenge.
"""

import asyncio
import sys
from pathlib import Path

ROOT = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.async_api import async_playwright

from src.runtime import configure_playwright_browsers_path, ensure_stdio


PROFILE_DIR = ROOT / ".playwright_tmall_profile"
STORAGE_STATE = ROOT / ".tmall_storage_state.json"
START_URL = "https://detail.tmall.com/item.htm?id=1043649529875&skuId=6065540321781"


async def main():
    configure_playwright_browsers_path(ROOT, getattr(sys, 'frozen', False))
    ensure_stdio()
    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            viewport={"width": 1440, "height": 900},
            locale="zh-CN",
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
            ],
        )
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(START_URL, wait_until="domcontentloaded", timeout=30000)
        print(f"已打开天猫会话初始化页面: {START_URL}")
        print("请在浏览器中手动完成登录/验证码。")
        print("完成后直接关闭浏览器窗口，脚本会自动保存会话状态并退出。")
        while context.pages:
            try:
                await context.storage_state(path=str(STORAGE_STATE))
            except Exception:
                pass
            await asyncio.sleep(3)
        try:
            await context.storage_state(path=str(STORAGE_STATE))
        except Exception:
            pass
        try:
            await context.close()
        except Exception:
            pass


if __name__ == "__main__":
    asyncio.run(main())
