import unittest

from src.ocr_handler import format_ocr_lines_with_layout


class OCRLayoutTests(unittest.TestCase):
    def test_preserves_line_breaks_from_paddle_boxes(self):
        paddle_lines = [
            ([[10, 10], [70, 10], [70, 30], [10, 30]], ("第一行", 0.98)),
            ([[12, 50], [82, 50], [82, 70], [12, 70]], ("第二行", 0.97)),
        ]

        self.assertEqual(
            format_ocr_lines_with_layout(paddle_lines),
            "第一行\n第二行",
        )

    def test_sorts_same_line_by_x_and_inserts_gap_spaces(self):
        paddle_lines = [
            ([[160, 10], [230, 10], [230, 30], [160, 30]], ("右侧", 0.98)),
            ([[10, 11], [60, 11], [60, 31], [10, 31]], ("左侧", 0.98)),
        ]

        self.assertEqual(
            format_ocr_lines_with_layout(paddle_lines),
            "左侧   右侧",
        )

    def test_filters_low_confidence_text(self):
        paddle_lines = [
            ([[10, 10], [70, 10], [70, 30], [10, 30]], ("保留", 0.8)),
            ([[10, 50], [70, 50], [70, 70], [10, 70]], ("丢弃", 0.3)),
        ]

        self.assertEqual(format_ocr_lines_with_layout(paddle_lines), "保留")


if __name__ == "__main__":
    unittest.main()
