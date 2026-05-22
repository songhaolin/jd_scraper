import unittest
from pathlib import Path

from src.scraper import (
    build_legacy_desc_urls,
    build_tmall_getdesc_url,
    detect_platform,
    build_tmall_desc_urls,
    extract_desc_url,
    extract_image_urls_from_detail_html,
    extract_product_id,
    extract_tmall_image_urls_from_getdesc_payload,
    JDScraper,
)


class DetailImageParsingTests(unittest.TestCase):
    def test_detects_jd_platform(self):
        self.assertEqual(detect_platform("https://item.jd.com/100012345678.html"), "jd")

    def test_detects_tmall_platform(self):
        self.assertEqual(
            detect_platform("https://detail.tmall.com/item.htm?id=1044473316658"),
            "tmall",
        )

    def test_returns_none_for_unsupported_platform(self):
        self.assertIsNone(detect_platform("https://example.com/item"))

    def test_extracts_tmall_item_id(self):
        self.assertEqual(
            extract_product_id("https://detail.tmall.com/item.htm?id=1044473316658"),
            "1044473316658",
        )

    def test_builds_tmall_desc_urls_for_item_id(self):
        self.assertEqual(
            build_tmall_desc_urls("1044473316658"),
            [
                "https://h5api.m.tmall.com/h5/mtop.taobao.detail.getdesc/6.0/",
            ],
        )

    def test_builds_signed_tmall_getdesc_url(self):
        url = build_tmall_getdesc_url(
            product_id="1044473316658",
            token="testtoken",
            timestamp_ms="1700000000000",
            desc_type="0",
        )

        self.assertIn("api=mtop.taobao.detail.getdesc", url)
        self.assertIn("appKey=12574478", url)
        self.assertIn("v=6.0", url)
        self.assertIn("sign=b5d0f109de4ec2ae1b956bc626f9b39f", url)
        self.assertIn("%22id%22%3A%221044473316658%22", url)
        self.assertIn("%22type%22%3A%220%22", url)

    def test_extracts_tmall_getdesc_pages_and_price_image(self):
        payload = r'''
        {"api":"mtop.taobao.detail.getdesc","data":{"wdescContent":{"pages":["<img size=790x1370>//img.alicdn.com/imgextra/i4/845818659/detail-a.jpg</img>","<img size=790x1298>//img.alicdn.com/imgextra/i4/845818659/detail-b.jpg</img>"]},"priceDescImg":"https://img.alicdn.com/imgextra/i3/O1CN01Price_!!6000000002284-2-tps-1125-1446.png"},"ret":["SUCCESS::调用成功"],"v":"6.0"}
        '''

        self.assertEqual(
            extract_tmall_image_urls_from_getdesc_payload(payload),
            [
                "https://img.alicdn.com/imgextra/i4/845818659/detail-a.jpg",
                "https://img.alicdn.com/imgextra/i4/845818659/detail-b.jpg",
                "https://img.alicdn.com/imgextra/i3/O1CN01Price_!!6000000002284-2-tps-1125-1446.png",
            ],
        )

    def test_extracts_tmall_getdesc_pc_desc_content(self):
        payload = r'''
        mtopjsonp1({"data":{"pcDescContent":"<div><img src=\"//img.alicdn.com/imgextra/i1/123/detail-a.jpg\"><img src=\"//img.alicdn.com/tfs/icon.png\"></div>"},"ret":["SUCCESS::调用成功"]})
        '''

        self.assertEqual(
            extract_tmall_image_urls_from_getdesc_payload(payload),
            ["https://img.alicdn.com/imgextra/i1/123/detail-a.jpg"],
        )

    def test_extracts_desc_url_from_item_config(self):
        html = """
        <script>
        window.pageConfig = {
            product: {
                desc: '//api.m.jd.com/description/channel?appid=item-v3&functionId=pc_description_channel&skuId=100006711834&mainSkuId=100006711834&charset=utf-8&cdn=2',
            }
        };
        </script>
        """

        self.assertEqual(
            extract_desc_url(html),
            "https://api.m.jd.com/description/channel?appid=item-v3&functionId=pc_description_channel&skuId=100006711834&mainSkuId=100006711834&charset=utf-8&cdn=2",
        )

    def test_extracts_images_from_json_detail_content(self):
        payload = r"""
        {"content":"<div><img data-lazyload=\"//img30.360buyimg.com/sku/jfs/t1/detail-a.jpg\"/><img src=\"//img20.360buyimg.com/vc/jfs/t1/detail-b.png!q70\"/></div>"}
        """

        self.assertEqual(
            extract_image_urls_from_detail_html(payload),
            [
                "https://img30.360buyimg.com/sku/jfs/t1/detail-a.jpg",
                "https://img20.360buyimg.com/vc/jfs/t1/detail-b.png!q70",
            ],
        )

    def test_filters_main_images_icons_and_duplicates(self):
        payload = """
        <img src="//img14.360buyimg.com/n1/s720x720_jfs/t1/main.jpg">
        <img src="//img11.360buyimg.com/img/jfs/t1/icon.png">
        <img src="//img30.360buyimg.com/sku/jfs/t1/detail.jpg">
        <img data-lazyload="//img30.360buyimg.com/sku/jfs/t1/detail.jpg">
        """

        self.assertEqual(
            extract_image_urls_from_detail_html(payload),
            ["https://img30.360buyimg.com/sku/jfs/t1/detail.jpg"],
        )

    def test_extracts_images_from_legacy_showdesc_payload(self):
        payload = r'''
        showdesc({"content":"<div><img src=\"//img30.360buyimg.com/sku/jfs/t1/detail-a.jpg\"/><img data-lazyload=\"//img30.360buyimg.com/sku/jfs/t1/detail-b.jpg\"/></div>"})
        '''

        self.assertEqual(
            extract_image_urls_from_detail_html(payload),
            [
                "https://img30.360buyimg.com/sku/jfs/t1/detail-a.jpg",
                "https://img30.360buyimg.com/sku/jfs/t1/detail-b.jpg",
            ],
        )

    def test_builds_legacy_desc_urls_for_sku(self):
        self.assertEqual(
            build_legacy_desc_urls("100006711834"),
            [
                "https://d.3.cn/desc/100006711834",
                "https://dx.3.cn/desc/100006711834",
            ],
        )


class DetailImageFallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_uses_original_product_id_when_page_url_was_redirected(self):
        class RedirectedPage:
            url = "https://passport.jd.com/new/login.aspx?ReturnUrl=https%3A%2F%2Fitem.jd.com%2F100039340146.html"

            async def content(self):
                return "<html><title>京东</title></html>"

        scraper = JDScraper(Path("output"), workers=1)
        called = []

        async def fake_desc_api(page):
            return []

        async def fake_legacy_desc(product_id):
            called.append(product_id)
            return ["https://img30.360buyimg.com/sku/jfs/t1/detail.jpg"]

        scraper._get_detail_images_from_desc_api = fake_desc_api
        scraper._get_detail_images_from_legacy_desc = fake_legacy_desc

        self.assertEqual(
            await scraper._get_detail_images(RedirectedPage(), "100039340146"),
            ["https://img30.360buyimg.com/sku/jfs/t1/detail.jpg"],
        )
        self.assertEqual(called, ["100039340146"])


if __name__ == "__main__":
    unittest.main()
