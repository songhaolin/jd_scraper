# -*- coding: utf-8 -*-
"""
京东商品详情图爬虫核心模块
使用 Playwright 处理JS渲染和懒加载图片
"""

import asyncio
import hashlib
import html
import json
import re
import time
import random
import httpx
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from urllib.parse import urlparse, parse_qs, quote
from PIL import Image, UnidentifiedImageError

from playwright.async_api import async_playwright, Page, TimeoutError as PlaywrightTimeout

from src.ocr_handler import OCRHandler
from src.logger import setup_logger

logger = setup_logger()

# 反爬 User-Agent 池
UA_POOL = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36',
]


def extract_product_id(url: str) -> Optional[str]:
    """从商品URL中提取商品ID"""
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)

    if "tmall.com" in parsed.netloc.lower() and 'id' in qs:
        return qs['id'][0]

    # 格式: https://item.jd.com/12345678.html
    m = re.search(r'item\.jd\.com/(\d+)\.html', url)
    if m:
        return m.group(1)
    # 格式: https://item.jd.com/12345678.html?xxx  或 /product/xxx
    m = re.search(r'/(\d{6,})', url)
    if m:
        return m.group(1)
    # 查询参数 sku=xxx
    if 'sku' in qs:
        return qs['sku'][0]
    return None


def detect_platform(url: str) -> Optional[str]:
    """识别商品链接所属平台。"""
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "jd.com" in host or "3.cn" in host:
        return "jd"
    if "tmall.com" in host:
        return "tmall"
    return None


def sanitize_dirname(name: str) -> str:
    """清理目录名中的非法字符"""
    name = re.sub(r'[\\/:*?"<>|]', '_', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name[:80]  # 限制长度


def normalize_image_url(url: str) -> Optional[str]:
    if not url:
        return None
    url = html.unescape(url).strip().strip('"\'')
    if url.startswith("//"):
        url = "https:" + url
    if url.startswith("http://"):
        url = "https://" + url[len("http://"):]
    if not url.startswith("https://"):
        return None
    return url


def extract_desc_url(page_html: str) -> Optional[str]:
    """Extract JD's product-description endpoint from item page config."""
    patterns = [
        r"desc\s*:\s*'([^']*description/channel[^']*)'",
        r'desc\s*:\s*"([^"]*description/channel[^"]*)"',
    ]
    for pattern in patterns:
        match = re.search(pattern, page_html)
        if match:
            return normalize_image_url(match.group(1))
    return None


def build_legacy_desc_urls(product_id: str) -> List[str]:
    """Build guest-accessible JD legacy detail-description endpoints."""
    return [
        f"https://d.3.cn/desc/{product_id}",
        f"https://dx.3.cn/desc/{product_id}",
    ]


def build_tmall_desc_urls(product_id: str) -> List[str]:
    """Build Tmall/Taobao detail-description endpoint candidates."""
    return ["https://h5api.m.tmall.com/h5/mtop.taobao.detail.getdesc/6.0/"]


TMALL_MTOP_APP_KEY = "12574478"
TMALL_GETDESC_ENDPOINT = build_tmall_desc_urls("")[0]


def build_tmall_getdesc_url(
    product_id: str,
    token: str,
    timestamp_ms: Optional[str] = None,
    desc_type: str = "0",
) -> str:
    """Build signed Tmall mtop getdesc API URL."""
    timestamp_ms = timestamp_ms or str(int(time.time() * 1000))
    data = json.dumps({"id": product_id, "type": desc_type}, separators=(",", ":"), ensure_ascii=False)
    sign_base = f"{token}&{timestamp_ms}&{TMALL_MTOP_APP_KEY}&{data}"
    sign = hashlib.md5(sign_base.encode("utf-8")).hexdigest()
    query = (
        f"jsv=2.7.5&appKey={TMALL_MTOP_APP_KEY}&t={timestamp_ms}&sign={sign}"
        "&api=mtop.taobao.detail.getdesc&v=6.0&type=originaljson&dataType=json"
        f"&timeout=20000&data={quote(data, safe='')}"
    )
    return f"{TMALL_GETDESC_ENDPOINT}?{query}"


def _is_detail_image_url(url: str) -> bool:
    lowered = url.lower()
    blocked = [
        "n1/s720x720",
        "n5/s54x54",
        "s54x54",
        "icon",
        "logo",
        "sprite",
        "avatar",
        "coupon",
        "qrcode",
        "/u/jfs/",
    ]
    if any(token in lowered for token in blocked):
        return False
    return any(host in lowered for host in ("360buyimg.com", "jdimg.com"))


def extract_image_urls_from_detail_html(detail_payload: str) -> List[str]:
    """Extract detail-image URLs from JD description HTML or JSON payload."""
    if not detail_payload:
        return []

    candidates = [detail_payload]
    try:
        data = json.loads(detail_payload)
        if isinstance(data, dict):
            for key in ("content", "wdis", "description", "wareQD"):
                value = data.get(key)
                if isinstance(value, str):
                    candidates.append(value)
    except Exception:
        pass

    urls = []
    attr_patterns = [
        r"""(?:src|data-lazyload|data-lazy-img|data-src|data-original)\s*=\s*["']([^"']+)["']""",
        r"""background(?:-image)?\s*:\s*url\(([^)]+)\)""",
    ]
    direct_pattern = r"""(?:https?:)?//[^"'()<>\s\\]+?\.(?:jpg|jpeg|png|webp|gif)(?:![^"'()<>\s\\]*)?"""

    for text in candidates:
        text = html.unescape(text).replace('\\"', '"')
        found = []
        for pattern in attr_patterns:
            found.extend(re.findall(pattern, text, flags=re.IGNORECASE))
        found.extend(re.findall(direct_pattern, text, flags=re.IGNORECASE))

        for raw_url in found:
            url = normalize_image_url(raw_url)
            if url and _is_detail_image_url(url) and url not in urls:
                urls.append(url)

    return urls


def _is_tmall_detail_image_url(url: str) -> bool:
    lowered = url.lower()
    blocked = [
        "icon",
        "logo",
        "sprite",
        "avatar",
        "qrcode",
        "sm_",
    ]
    if any(token in lowered for token in blocked):
        return False
    if "imgextra" in lowered:
        return True
    return any(token in lowered for token in ("/bao/uploaded/", "taobaocdn.com/imgextra"))


def _loads_mtop_json(payload: str) -> Optional[Dict]:
    text = (payload or "").strip()
    if not text:
        return None
    if not text.startswith("{"):
        match = re.search(r"\((\{.*\})\)\s*;?\s*$", text, flags=re.DOTALL)
        if match:
            text = match.group(1)
    try:
        data = json.loads(text)
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def extract_tmall_image_urls_from_getdesc_payload(payload: str) -> List[str]:
    """Extract Tmall detail-image URLs from mtop.taobao.detail.getdesc payload."""
    data = _loads_mtop_json(payload)
    if not data:
        return []

    detail_data = data.get("data")
    if not isinstance(detail_data, dict):
        return []

    candidates = []
    wdesc_content = detail_data.get("wdescContent")
    if isinstance(wdesc_content, dict):
        pages = wdesc_content.get("pages")
        if isinstance(pages, list):
            candidates.extend(str(page) for page in pages if page)

    pc_desc_content = detail_data.get("pcDescContent")
    if isinstance(pc_desc_content, str):
        candidates.append(pc_desc_content)

    price_desc_img = detail_data.get("priceDescImg")
    if isinstance(price_desc_img, str):
        candidates.append(price_desc_img)

    urls = []
    direct_pattern = r"""(?:https?:)?//[^"'()<>\s\\]+?\.(?:jpg|jpeg|png|webp|gif)(?:_[^"'()<>\s\\]*)?"""
    attr_pattern = r"""(?:src|data-src|data-ks-lazyload|data-lazyload|data-original|data-lazy-img)\s*=\s*["']([^"']+)["']"""
    for text in candidates:
        text = html.unescape(text).replace('\\"', '"').replace("\\/", "/")
        found = re.findall(attr_pattern, text, flags=re.IGNORECASE)
        found.extend(re.findall(direct_pattern, text, flags=re.IGNORECASE))
        for raw_url in found:
            url = normalize_image_url(raw_url)
            if url and _is_tmall_detail_image_url(url) and url not in urls:
                urls.append(url)
    return urls


class JDScraper:
    def __init__(self, output_dir: Path, headless: bool = True, workers: int = 2):
        self.output_dir = Path(output_dir)
        self.headless = headless
        self.workers = workers
        self.ocr = OCRHandler()
        self.tmall_profile_dir = Path.cwd() / ".playwright_tmall_profile"
        self.tmall_storage_state = Path.cwd() / ".tmall_storage_state.json"

    async def run(self, urls: List[str]) -> List[Dict]:
        """批量处理 URL 列表。"""
        results = []
        semaphore = asyncio.Semaphore(self.workers)
        has_jd = any(detect_platform(url) == "jd" for url in urls)

        async def process_one(browser, url: str, idx: int):
            async with semaphore:
                logger.info(f"[{idx+1}/{len(urls)}] 开始处理: {url}")
                try:
                    result = await self._scrape_product(browser, url)
                    if result:
                        results.append(result)
                        logger.info(f"[{idx+1}/{len(urls)}] ✅ 完成: {result['product_name']} "
                                    f"({len(result['images'])} 张图)")
                    else:
                        logger.warning(f"[{idx+1}/{len(urls)}] ⚠️ 未获取到图片: {url}")
                except Exception as e:
                    logger.error(f"[{idx+1}/{len(urls)}] ❌ 处理失败: {url} => {e}")

        if not has_jd:
            tasks = [process_one(None, url, i) for i, url in enumerate(urls)]
            await asyncio.gather(*tasks)
            return results

        async with async_playwright() as p:
            logger.info(f"启动浏览器: headless={self.headless}")
            browser = None
            try:
                browser = await asyncio.wait_for(
                    p.chromium.launch(
                        headless=self.headless,
                        args=[
                            '--disable-blink-features=AutomationControlled',
                            '--no-sandbox',
                            '--disable-dev-shm-usage',
                        ],
                    ),
                    timeout=60,
                )
            except asyncio.TimeoutError:
                logger.error("启动浏览器超时（60秒）：可能 Playwright/Chromium 未正确安装、被安全软件拦截，或浏览器路径不可用。")
                raise
            except Exception as e:
                logger.error(f"启动浏览器失败: {e}")
                raise

            try:
                tasks = [process_one(browser, url, i) for i, url in enumerate(urls)]
                await asyncio.gather(*tasks)
            finally:
                if browser:
                    await browser.close()

        return results

    async def _scrape_product(self, browser, url: str) -> Optional[Dict]:
        """爬取单个商品详情图。"""
        platform = detect_platform(url)
        if platform == "jd":
            if browser is None:
                logger.warning("京东链接需要浏览器上下文")
                return None
            return await self._scrape_jd_product(browser, url)
        if platform == "tmall":
            return await self._scrape_tmall_product(url)
        logger.warning(f"不支持的商品链接: {url}")
        return None

    async def _scrape_jd_product(self, browser, url: str) -> Optional[Dict]:
        """爬取京东商品详情图"""
        product_id = extract_product_id(url)
        if not product_id:
            logger.warning(f"无法提取商品ID: {url}")
            return None

        context = await browser.new_context(
            user_agent=random.choice(UA_POOL),
            viewport={'width': 1920, 'height': 1080},
            locale='zh-CN',
            extra_http_headers={
                'Accept-Language': 'zh-CN,zh;q=0.9',
                'Referer': 'https://www.jd.com/',
            }
        )

        try:
            page = await context.new_page()
            # 隐藏 webdriver 特征
            await page.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                window.chrome = {runtime: {}};
            """)

            logger.info("  打开商品页面...")
            await page.goto(url, wait_until='domcontentloaded', timeout=30000)
            await asyncio.sleep(random.uniform(1.5, 3.0))

            # 获取商品名称
            product_name = await self._get_product_name(page, product_id)
            logger.info(f"  商品名称: {product_name}")

            # 创建商品目录
            dir_name = sanitize_dirname(f"{product_name}_{product_id}")
            product_dir = self.output_dir / dir_name
            product_dir.mkdir(parents=True, exist_ok=True)

            # 滚动到详情区域并触发懒加载
            logger.info("  提取详情图...")
            detail_imgs = await self._get_detail_images(page, product_id)
            logger.info(f"  找到详情图: {len(detail_imgs)} 张")

            if not detail_imgs:
                return None

            # 下载图片
            image_records = await self._download_images(detail_imgs, product_dir, platform="jd")

            # OCR 提取文案
            logger.info(f"  开始OCR识别 {len(image_records)} 张图片...")
            for rec in image_records:
                rec['text'] = self.ocr.extract_text(rec['local_path'])
                logger.debug(f"    第{rec['screen_no']}屏 OCR完成, 文字长度: {len(rec['text'])}")

            return {
                'product_id': product_id,
                'product_name': product_name,
                'url': url,
                'product_dir': str(product_dir),
                'images': image_records,
            }

        finally:
            await context.close()

    async def _scrape_tmall_product(self, url: str) -> Optional[Dict]:
        """通过天猫详情接口爬取商品详情图。"""
        product_id = extract_product_id(url)
        if not product_id:
            logger.warning(f"无法提取天猫商品ID: {url}")
            return None

        product_name = f"tmall_{product_id}"
        dir_name = sanitize_dirname(f"{product_name}_{product_id}")
        product_dir = self.output_dir / dir_name
        product_dir.mkdir(parents=True, exist_ok=True)

        logger.info("  提取天猫详情图接口...")
        detail_imgs = await self._get_tmall_detail_images(product_id)
        logger.info(f"  找到详情图: {len(detail_imgs)} 张")

        if not detail_imgs:
            return None

        image_records = await self._download_images(detail_imgs, product_dir, platform="tmall")

        logger.info(f"  开始OCR识别 {len(image_records)} 张图片...")
        for rec in image_records:
            rec['text'] = self.ocr.extract_text(rec['local_path'])
            logger.debug(f"    第{rec['screen_no']}屏 OCR完成, 文字长度: {len(rec['text'])}")

        return {
            'product_id': product_id,
            'product_name': product_name,
            'url': url,
            'product_dir': str(product_dir),
            'images': image_records,
        }

    async def _get_tmall_product_name(self, page: Page, product_id: str) -> str:
        """获取天猫商品名称"""
        selectors = [
            '.tb-detail-hd h1',
            'h1',
            '[class*="ItemHeader"] [class*="mainTitle"]',
            '[class*="mainTitle"]',
            '[class*="title"]',
        ]
        for sel in selectors:
            try:
                elem = page.locator(sel).first
                text = await elem.text_content(timeout=3000)
                if text and text.strip():
                    return text.strip()
            except Exception:
                continue

        title = await page.title()
        name = re.sub(r'[-_].*(天猫|tmall).*$', '', title, flags=re.IGNORECASE).strip()
        return name or f"tmall_{product_id}"

    async def _is_tmall_blocked_page(self, page: Page) -> bool:
        """识别登录页或安全验证页，避免把验证页素材当成商品详情。"""
        try:
            title = (await page.title()).lower()
            current_url = page.url.lower()
            body_text = (await page.locator("body").inner_text(timeout=3000)).strip()
        except Exception:
            return False

        if any(token in current_url for token in ("login", "passport", "baxia", "punish")):
            return True
        if title in ("登录", "login") or "login" in title:
            return True
        blocked_markers = ["登录", "安全验证", "验证码", "滑块", "baxia", "passport"]
        return any(marker in body_text for marker in blocked_markers)

    async def _get_tmall_detail_images(self, product_id: str) -> List[str]:
        """获取天猫详情图接口返回的图片 URL。"""
        return await self._get_tmall_detail_images_from_desc_api(product_id)

    async def _get_tmall_detail_images_from_desc_api(self, product_id: str) -> List[str]:
        """从天猫 mtop getdesc 接口获取详情图。"""
        token, cookies = self._load_tmall_session_for_httpx()
        if not token:
            logger.warning(f"  未能从会话文件获取 _m_h5_tk token: {self.tmall_storage_state}")
            logger.warning("  请先点击“初始化天猫会话”，打开天猫页面后等待会话保存")
            return []

        headers = {
            'user-agent': random.choice(UA_POOL),
            'referer': f'https://detail.tmall.com/item.htm?id={product_id}',
            'accept': 'application/json, text/javascript, */*; q=0.01',
        }

        async with httpx.AsyncClient(headers=headers, timeout=20, follow_redirects=False) as client:
            for desc_type in ('0', '1'):
                desc_url = build_tmall_getdesc_url(product_id, token, desc_type=desc_type)
                safe_url = re.sub(r'(&sign=)[^&]+', r'\1...', desc_url)
                logger.info(f"  tmall getdesc url: {safe_url}")
                try:
                    resp = await client.get(desc_url, cookies=cookies)
                except Exception as e:
                    logger.warning(f"  tmall getdesc request failed: {e}")
                    continue

                if resp.status_code != 200:
                    logger.warning(f"  tmall getdesc returned HTTP {resp.status_code}")
                    continue

                text = resp.text
                if 'RGV587_ERROR' in text or 'login.taobao.com' in text or '验证码' in text:
                    logger.warning("  tmall getdesc returned login/security challenge")
                    continue

                imgs = extract_tmall_image_urls_from_getdesc_payload(text)
                if imgs:
                    return imgs

        return []

    def _load_tmall_session_for_httpx(self) -> Tuple[Optional[str], httpx.Cookies]:
        """从初始化保存的 storage_state 读取 mtop token 和 Cookie。"""
        cookies = httpx.Cookies()
        if not self.tmall_storage_state.exists():
            return None, cookies

        try:
            state = json.loads(self.tmall_storage_state.read_text(encoding='utf-8'))
        except Exception as e:
            logger.warning(f"  读取天猫会话文件失败: {e}")
            return None, cookies

        token = None
        for cookie in state.get('cookies', []):
            domain = cookie.get('domain') or ''
            name = cookie.get('name') or ''
            value = cookie.get('value') or ''
            if 'taobao.com' in domain or 'tmall.com' in domain:
                cookies.set(name, value, domain=domain, path=cookie.get('path') or '/')
            if name == '_m_h5_tk' and value:
                token = value.split('_', 1)[0]

        return token, cookies

    async def _get_product_name(self, page: Page, product_id: str) -> str:
        """获取商品名称"""
        selectors = [
            '.sku-name',
            '[class*="SkuName"]',
            'h1.name',
            '#itemInfo .sku-name',
            '.product-intro .title',
        ]
        for sel in selectors:
            try:
                elem = page.locator(sel).first
                text = await elem.text_content(timeout=3000)
                if text and text.strip():
                    return text.strip()
            except Exception:
                continue
        # title 标签兜底
        title = await page.title()
        name = title.split('-')[0].strip() if '-' in title else title
        return name or f"product_{product_id}"

    async def _get_detail_images(self, page: Page, product_id: Optional[str] = None) -> List[str]:
        imgs = await self._get_detail_images_from_desc_api(page)
        if imgs:
            logger.info(f"  detail api images: {len(imgs)}")
            return imgs
        product_id = product_id or extract_product_id(page.url)
        if product_id:
            imgs = await self._get_detail_images_from_legacy_desc(product_id)
            if imgs:
                logger.info(f"  legacy desc images: {len(imgs)}")
                return imgs
        """获取商品详情区域图片URL（触发懒加载）"""
        # 先滚动到详情tab并点击
        detail_tab_selectors = [
            'a[data-anchor="#detail"]',
            '.tab-main li:has-text("商品介绍")',
            '#detail-tab',
        ]
        for sel in detail_tab_selectors:
            try:
                elem = page.locator(sel).first
                if await elem.is_visible(timeout=2000):
                    await elem.click()
                    await asyncio.sleep(1)
                    break
            except Exception:
                continue

        # 滚动触发懒加载
        await self._scroll_detail_area(page)

        # 提取详情图
        imgs = await page.evaluate("""
            () => {
                const detailSelectors = [
                    '#detail .tab-con',
                    '#detail',
                    '#J-detail-content',
                    '#J-detail',
                    '.detail-content',
                    '.ssd-module-wrap',
                ];
                let container = null;
                for (const sel of detailSelectors) {
                    const el = document.querySelector(sel);
                    if (el) { container = el; break; }
                }
                if (!container) container = document.body;

                const imgEls = container.querySelectorAll('img');
                const urls = [];
                for (const img of imgEls) {
                    const src = img.src || img.dataset.lazyImg || img.dataset.src
                                 || img.dataset.original || img.dataset.lazyload
                                 || img.getAttribute('data-lazy-img')
                                 || img.getAttribute('data-lazyload');
                    if (!src) continue;
                    // 过滤非内容图（logo/icon等）
                    const lower = src.toLowerCase();
                    if (lower.includes('icon') || lower.includes('logo') || lower.includes('sprite')) continue;
                    if (lower.includes('n1/s720x720') || lower.includes('n5/s54x54') || lower.includes('s54x54')) continue;
                    try {
                        const w = img.naturalWidth || img.width;
                        const h = img.naturalHeight || img.height;
                        // 保留宽度 >= 200px 的图（详情图通常很宽）
                        if (w > 0 && w < 200) continue;
                    } catch(e) {}
                    // 修正协议
                    const fixed = src.startsWith('//') ? 'https:' + src : src;
                    if (fixed.startsWith('http') && !urls.includes(fixed)) {
                        urls.push(fixed);
                    }
                }
                return urls;
            }
        """)

        # 去除重复 & 过滤小图
        return [img for img in dict.fromkeys(imgs) if _is_detail_image_url(img)]

    async def _get_detail_images_from_legacy_desc(self, product_id: str) -> List[str]:
        headers = {
            'User-Agent': random.choice(UA_POOL),
            'Referer': f'https://item.jd.com/{product_id}.html',
            'Accept': '*/*',
        }
        async with httpx.AsyncClient(headers=headers, timeout=20, follow_redirects=True) as client:
            for desc_url in build_legacy_desc_urls(product_id):
                try:
                    logger.info(f"  legacy desc url: {desc_url}")
                    resp = await client.get(desc_url)
                except Exception as e:
                    logger.warning(f"  legacy desc request failed: {e}")
                    continue
                if resp.status_code != 200:
                    logger.warning(f"  legacy desc returned HTTP {resp.status_code}")
                    continue
                imgs = extract_image_urls_from_detail_html(resp.text)
                if imgs:
                    return imgs
        return []

    async def _get_detail_images_from_desc_api(self, page: Page) -> List[str]:
        page_html = await page.content()
        desc_url = extract_desc_url(page_html)
        if not desc_url:
            logger.debug("  detail api url not found")
            return []

        logger.info(f"  detail api url: {desc_url}")
        try:
            payload = await page.evaluate(
                """
                async (url) => {
                    const response = await fetch(url, {
                        credentials: 'include',
                        headers: {
                            'accept': 'application/json, text/javascript, */*; q=0.01'
                        }
                    });
                    return {
                        ok: response.ok,
                        status: response.status,
                        text: await response.text()
                    };
                }
                """,
                desc_url,
            )
        except Exception as e:
            logger.warning(f"  detail api request failed: {e}")
            return []

        if not payload.get("ok"):
            logger.warning(f"  detail api returned HTTP {payload.get('status')}")
            return []

        return extract_image_urls_from_detail_html(payload.get("text", ""))

    async def _scroll_detail_area(self, page: Page):
        """模拟滚动，触发懒加载"""
        scroll_height = await page.evaluate("document.body.scrollHeight")
        current = 0
        step = 800
        while current < scroll_height:
            await page.evaluate(f"window.scrollTo(0, {current})")
            await asyncio.sleep(0.15)
            current += step
        # 回到顶部
        await page.evaluate("window.scrollTo(0, 0)")
        await asyncio.sleep(0.5)
        # 再次获取高度（懒加载后可能增加）
        new_height = await page.evaluate("document.body.scrollHeight")
        if new_height > scroll_height:
            current = scroll_height
            while current < new_height:
                await page.evaluate(f"window.scrollTo(0, {current})")
                await asyncio.sleep(0.12)
                current += step

    async def _download_images(self, img_urls: List[str], product_dir: Path, platform: str = "jd") -> List[Dict]:
        """下载图片到本地目录"""
        records = []
        referer = 'https://detail.tmall.com/' if platform == "tmall" else 'https://item.jd.com/'
        headers = {
            'User-Agent': random.choice(UA_POOL),
            'Referer': referer,
        }

        async with httpx.AsyncClient(headers=headers, timeout=20, follow_redirects=True) as client:
            for idx, url in enumerate(img_urls, start=1):
                screen_no = idx
                # 确定扩展名
                ext = 'jpg'
                for e in ['png', 'webp', 'gif', 'jpeg']:
                    if e in url.lower():
                        ext = e if e != 'jpeg' else 'jpg'
                        break
                filename = f"第{screen_no:02d}屏.{ext}"
                local_path = product_dir / filename

                if local_path.exists():
                    logger.debug(f"    跳过（已存在）: {filename}")
                    records.append({
                        'screen_no': screen_no,
                        'filename': filename,
                        'local_path': str(local_path),
                        'url': url,
                        'text': '',
                    })
                    continue

                try:
                    resp = await client.get(url)
                    content_type = resp.headers.get('content-type', '').lower()
                    if resp.status_code == 200 and content_type.startswith('image/'):
                        local_path.write_bytes(resp.content)
                        try:
                            with Image.open(local_path) as img:
                                img.verify()
                        except (UnidentifiedImageError, OSError):
                            logger.warning(f"    跳过无效图片内容: {url}")
                            local_path.unlink(missing_ok=True)
                            continue
                        logger.debug(f"    下载成功: {filename} ({len(resp.content)//1024}KB)")
                        records.append({
                            'screen_no': screen_no,
                            'filename': filename,
                            'local_path': str(local_path),
                            'url': url,
                            'text': '',
                        })
                    else:
                        logger.warning(f"    下载失败 [{resp.status_code}/{content_type or 'unknown'}]: {url}")
                except Exception as e:
                    logger.warning(f"    下载异常: {url} => {e}")

                await asyncio.sleep(random.uniform(0.2, 0.6))

        return records
