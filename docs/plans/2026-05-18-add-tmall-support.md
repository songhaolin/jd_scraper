# Add Tmall Support Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Extend the existing JD detail-image OCR tool so it automatically detects JD vs Tmall product links, scrapes the correct platform detail images, and keeps the OCR/Excel output format unchanged.

**Architecture:** Add a thin platform-routing layer around the existing JD scraper. Keep the current JD extraction code as the JD adapter, add a Tmall adapter for `detail.tmall.com/item.htm?id=...`, and preserve the shared download/OCR/result-writing pipeline.

**Tech Stack:** Python 3, Playwright, httpx, PaddleOCR/Tesseract fallback, openpyxl, unittest.

---

## Current State

- `main.py` imports and instantiates `JDScraper` directly.
- `gui.py` imports and instantiates `JDScraper` directly.
- `src/scraper.py` mixes four responsibilities in one class:
  - URL/product-id parsing for JD.
  - Browser lifecycle and concurrent batch processing.
  - JD detail-image extraction.
  - Shared image download and OCR processing.
- `src/excel_handler.py` writes a platform-neutral result shape already:
  - `product_id`
  - `product_name`
  - `url`
  - `product_dir`
  - `images`
- Existing tests focus on JD detail-description extraction and OCR layout.

## Non-Goals

- Do not redesign OCR output.
- Do not change the Excel sheet layout in the first iteration.
- Do not remove or rewrite the working JD fallback paths.
- Do not require users to manually choose platform.
- Do not add login/cookie management in the first iteration.

---

## Task 1: Add Platform Detection Tests

**Files:**
- Modify: `tests/test_detail_images.py`
- Modify later: `src/scraper.py`

**Step 1: Write failing tests**

Add tests for URL platform and product ID detection:

```python
from src.scraper import detect_platform, extract_product_id


def test_detects_jd_platform(self):
    self.assertEqual(detect_platform("https://item.jd.com/100012345678.html"), "jd")


def test_detects_tmall_platform(self):
    self.assertEqual(detect_platform("https://detail.tmall.com/item.htm?id=1044473316658"), "tmall")


def test_extracts_tmall_item_id(self):
    self.assertEqual(
        extract_product_id("https://detail.tmall.com/item.htm?id=1044473316658"),
        "1044473316658",
    )
```

**Step 2: Run test to verify failure**

Run:

```bash
python -m unittest tests.test_detail_images -v
```

Expected:

- Fails because `detect_platform` does not exist.
- Fails because `extract_product_id` currently only handles JD-like URLs.

**Step 3: Implement minimal detection**

In `src/scraper.py`, add:

```python
def detect_platform(url: str) -> Optional[str]:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if "jd.com" in host or "3.cn" in host:
        return "jd"
    if "tmall.com" in host:
        return "tmall"
    return None
```

Update `extract_product_id(url)`:

```python
parsed = urlparse(url)
qs = parse_qs(parsed.query)
if "id" in qs and "tmall.com" in parsed.netloc.lower():
    return qs["id"][0]
```

Keep all existing JD parsing branches.

**Step 4: Run test to verify pass**

Run:

```bash
python -m unittest tests.test_detail_images -v
```

Expected: platform/product ID tests pass and existing JD tests still pass.

---

## Task 2: Introduce Platform Adapter Boundary

**Files:**
- Modify: `src/scraper.py`
- Modify: `main.py`
- Modify: `gui.py`
- Test: `tests/test_detail_images.py`

**Step 1: Preserve the public import name**

To avoid breaking `main.py`, `gui.py`, and existing user habits, keep `JDScraper` as the public batch runner class for now.

Inside `JDScraper`, introduce platform-specific helper methods instead of renaming the class immediately:

```python
async def _scrape_product(self, browser, url: str) -> Optional[Dict]:
    platform = detect_platform(url)
    if platform == "jd":
        return await self._scrape_jd_product(browser, url)
    if platform == "tmall":
        return await self._scrape_tmall_product(browser, url)
    logger.warning(f"Unsupported product URL: {url}")
    return None
```

**Step 2: Move current JD code**

Rename the current body of `_scrape_product` to `_scrape_jd_product` without changing behavior.

Keep these JD methods unchanged initially:

- `_get_product_name`
- `_get_detail_images`
- `_get_detail_images_from_legacy_desc`
- `_get_detail_images_from_desc_api`

Optionally rename later after tests pass:

- `_get_product_name` -> `_get_jd_product_name`
- `_get_detail_images` -> `_get_jd_detail_images`

**Step 3: Add unsupported URL test**

Add a test that `detect_platform("https://example.com/item")` returns `None`.

**Step 4: Run regression tests**

Run:

```bash
python -m unittest discover tests -v
```

Expected: all existing tests pass.

---

## Task 3: Add Tmall Product Name Extraction

**Files:**
- Modify: `src/scraper.py`
- Test: manual Playwright run with a real Tmall URL

**Step 1: Add Tmall method skeleton**

Add `_scrape_tmall_product(browser, url)` mirroring the JD flow:

```python
async def _scrape_tmall_product(self, browser, url: str) -> Optional[Dict]:
    product_id = extract_product_id(url)
    if not product_id:
        logger.warning(f"无法提取天猫商品ID: {url}")
        return None

    context = await browser.new_context(
        user_agent=random.choice(UA_POOL),
        viewport={"width": 1920, "height": 1080},
        locale="zh-CN",
        extra_http_headers={
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": "https://www.tmall.com/",
        },
    )
```

Use the same webdriver-hiding script as JD.

**Step 2: Add `_get_tmall_product_name`**

Use selectors in priority order:

```python
selectors = [
    "h1",
    ".tb-detail-hd h1",
    ".ItemHeader--mainTitle--",
    "[class*=ItemHeader] [class*=mainTitle]",
    "[class*=title]",
]
```

Fallback to `page.title()` and strip common suffixes such as `-tmall.com天猫` or `-天猫Tmall.com`.

**Step 3: Validate manually**

Run a single URL after Task 4 image extraction exists:

```bash
python main.py --url "https://detail.tmall.com/item.htm?id=1044473316658" --workers 1 --output output_tmall_test
```

Expected:

- Product directory contains the Tmall item id.
- Product name is not empty.

---

## Task 4: Add Tmall Detail Image Extraction

**Files:**
- Modify: `src/scraper.py`
- Test: `tests/test_detail_images.py`

**Step 1: Add pure parser helper for Tmall HTML snippets**

Add a parser function similar to JD detail parser:

```python
def _is_tmall_detail_image_url(url: str) -> bool:
    lowered = url.lower()
    blocked = ["icon", "logo", "sprite", "avatar", "qrcode", "sm_"]
    if any(token in lowered for token in blocked):
        return False
    return any(host in lowered for host in ("alicdn.com", "tbcdn.cn", "taobaocdn.com"))
```

Add:

```python
def extract_tmall_image_urls_from_html(html_text: str) -> List[str]:
    # support src, data-src, data-ks-lazyload, data-lazyload, data-original, background-image
```

**Step 2: Write parser tests**

Add tests with representative snippets:

```python
def test_extracts_tmall_lazy_images(self):
    html = '''
    <img data-ks-lazyload="//img.alicdn.com/imgextra/i1/123/detail-a.jpg">
    <img data-src="//gw.alicdn.com/imgextra/i2/123/detail-b.png">
    <img src="//img.alicdn.com/tfs/icon.png">
    '''
    self.assertEqual(
        extract_tmall_image_urls_from_html(html),
        [
            "https://img.alicdn.com/imgextra/i1/123/detail-a.jpg",
            "https://gw.alicdn.com/imgextra/i2/123/detail-b.png",
        ],
    )
```

**Step 3: Add Playwright DOM extraction**

Add `_get_tmall_detail_images(page)`:

- Click or scroll to detail area if a tab exists.
- Scroll the full page several times to trigger lazy loading.
- Check page frames because Tmall detail content may be rendered in an iframe.
- Extract `document.body.innerHTML` from the main page and each frame.
- Feed HTML into `extract_tmall_image_urls_from_html`.

Pseudo-code:

```python
async def _get_tmall_detail_images(self, page: Page) -> List[str]:
    await self._scroll_detail_area(page)
    html_chunks = [await page.content()]
    for frame in page.frames:
        try:
            html_chunks.append(await frame.content())
        except Exception:
            continue

    urls = []
    for chunk in html_chunks:
        urls.extend(extract_tmall_image_urls_from_html(chunk))
    return list(dict.fromkeys(urls))
```

**Step 4: Add JS-side extraction fallback**

If HTML parser returns nothing, evaluate DOM directly:

```javascript
Array.from(document.querySelectorAll('img')).map(img =>
  img.src || img.dataset.src || img.dataset.ksLazyload || img.dataset.lazyload || img.dataset.original
)
```

Filter with `_is_tmall_detail_image_url` after normalizing.

**Step 5: Manual validation**

Run:

```bash
python main.py --url "https://detail.tmall.com/item.htm?id=1044473316658" --workers 1 --output output_tmall_test
```

Expected:

- Logs show platform `tmall`.
- Logs show detail image count greater than 0.
- Images download into the product directory.

---

## Task 5: Share Download Headers by Platform

**Files:**
- Modify: `src/scraper.py`
- Test: manual JD and Tmall runs

**Step 1: Add platform argument to `_download_images`**

Current method hardcodes:

```python
"Referer": "https://item.jd.com/"
```

Change signature:

```python
async def _download_images(self, img_urls: List[str], product_dir: Path, platform: str = "jd") -> List[Dict]:
```

Set referer by platform:

```python
referer = "https://item.jd.com/" if platform == "jd" else "https://detail.tmall.com/"
```

**Step 2: Update calls**

JD branch:

```python
image_records = await self._download_images(detail_imgs, product_dir, platform="jd")
```

Tmall branch:

```python
image_records = await self._download_images(detail_imgs, product_dir, platform="tmall")
```

**Step 3: Verify image files**

Expected:

- JD still downloads normally.
- Tmall CDN images do not fail because of JD referer.

---

## Task 6: Keep Excel Output Stable, Optionally Add Platform Metadata

**Files:**
- Modify optional: `src/excel_handler.py`
- Test: `tests` plus manual Excel inspection

**Step 1: First iteration: no Excel schema change**

Do not change `详情图文案` sheet.

Do not change OCR text columns.

**Step 2: Optional small enhancement**

If desired, add `平台` to the `商品目录` sheet only:

```python
dir_headers = ['平台', '商品ID', '商品名称', '图片数量', '本地目录', '原始URL']
```

But this is not required for the first implementation because changing Excel columns can affect existing usage.

**Recommendation:** keep Excel unchanged in v1 Tmall support; add platform column in a later minor version only if useful.

---

## Task 7: Update UI and CLI Text Only

**Files:**
- Modify: `main.py`
- Modify: `gui.py`
- Modify: `README.md`

**Step 1: Update display text**

Change user-facing labels from JD-only to JD/Tmall where relevant:

- Tool title: `商品详情图爬取工具`
- Subtitle: `支持京东 / 天猫商品链接`
- CLI help: `单个商品URL`
- README examples: include one JD and one Tmall URL.

**Step 2: Do not add platform selector**

Keep automatic detection. The user should paste either platform URL and run.

---

## Task 8: End-to-End Verification

**Files:**
- No code changes unless failures reveal bugs.

**Step 1: Run unit tests**

```bash
python -m unittest discover tests -v
```

Expected: all tests pass.

**Step 2: Run JD smoke test**

Use a known working JD URL:

```bash
python main.py --url "https://item.jd.com/<known-sku>.html" --workers 1 --output output_jd_smoke
```

Expected:

- Same behavior as before.
- Excel format unchanged.

**Step 3: Run Tmall smoke test**

```bash
python main.py --url "https://detail.tmall.com/item.htm?id=1044473316658" --workers 1 --output output_tmall_smoke
```

Expected:

- Finds detail images.
- Downloads images.
- OCR text is written into the same Excel layout.

**Step 4: Run GUI smoke test**

Launch packaged or source GUI:

```bash
python gui.py
```

Expected:

- Single URL mode accepts JD and Tmall links.
- Excel batch mode can mix JD and Tmall links.

---

## Suggested Implementation Order

1. Platform detection and tests.
2. Refactor `_scrape_product` into routing plus JD branch with no behavior change.
3. Add Tmall product name extraction.
4. Add Tmall detail image extraction parser and tests.
5. Add Tmall Playwright extraction and manual smoke test.
6. Adjust download referer by platform.
7. Update UI/CLI/README wording.
8. Run full test suite and two-platform smoke tests.

## Key Risk Points

- Tmall may render detail content inside frames or delayed scripts, so extraction should inspect main document and frames.
- Tmall CDN image URLs may include suffixes or webp formats; keep the existing extension detection but ensure `webp` is accepted.
- Some Tmall pages may show login/captcha/anti-bot pages; first iteration should log a clear warning rather than blocking the whole batch.
- Existing JD behavior must be protected by tests before adding Tmall logic.
