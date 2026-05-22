# -*- coding: utf-8 -*-
"""
OCR 文字识别模块
优先使用 PaddleOCR（中文效果最好），回退到 pytesseract
"""

import os
import sys
from pathlib import Path
from typing import Optional

from src.logger import setup_logger

logger = setup_logger()


def _resource_dir() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(getattr(sys, '_MEIPASS', Path(sys.executable).parent))
    return Path(__file__).resolve().parents[1]


def _paddleocr_model_paths() -> dict:
    base_dir = _resource_dir() / 'ocr_models'
    return {
        'cls_model_dir': str(base_dir / 'cls' / 'ch_ppocr_mobile_v2.0_cls_infer'),
        'det_model_dir': str(base_dir / 'det' / 'ch' / 'ch_PP-OCRv4_det_infer'),
        'rec_model_dir': str(base_dir / 'rec' / 'ch' / 'ch_PP-OCRv4_rec_infer'),
    }


def _box_bounds(box):
    xs = [float(point[0]) for point in box]
    ys = [float(point[1]) for point in box]
    return min(xs), min(ys), max(xs), max(ys)


def _same_text_row(row, item) -> bool:
    if not row:
        return False
    row_y = sum(entry['cy'] for entry in row) / len(row)
    row_h = sum(entry['height'] for entry in row) / len(row)
    tolerance = max(8.0, row_h * 0.65)
    return abs(item['cy'] - row_y) <= tolerance


def format_ocr_lines_with_layout(ocr_lines, min_confidence: float = 0.6) -> str:
    """Format PaddleOCR lines by their boxes, preserving rough visual rows."""
    items = []
    for line in ocr_lines or []:
        if not line or len(line) < 2:
            continue
        box, text_info = line[0], line[1]
        if not isinstance(text_info, (list, tuple)) or not text_info:
            continue
        text = str(text_info[0]).strip()
        confidence = float(text_info[1]) if len(text_info) > 1 else 1.0
        if not text or confidence < min_confidence:
            continue
        try:
            left, top, right, bottom = _box_bounds(box)
        except Exception:
            continue
        items.append({
            'text': text,
            'left': left,
            'right': right,
            'cy': (top + bottom) / 2,
            'height': max(1.0, bottom - top),
        })

    if not items:
        return ''

    rows = []
    for item in sorted(items, key=lambda entry: (entry['cy'], entry['left'])):
        for row in rows:
            if _same_text_row(row, item):
                row.append(item)
                break
        else:
            rows.append([item])

    formatted_rows = []
    for row in rows:
        ordered = sorted(row, key=lambda entry: entry['left'])
        row_height = sum(entry['height'] for entry in ordered) / len(ordered)
        parts = [ordered[0]['text']]
        prev = ordered[0]
        for item in ordered[1:]:
            gap = item['left'] - prev['right']
            spaces = 1
            if gap > row_height * 1.2:
                spaces = min(6, max(2, round(gap / max(row_height * 1.5, 1.0))))
            parts.append(' ' * spaces + item['text'])
            prev = item
        formatted_rows.append(''.join(parts).strip())

    return '\n'.join(row for row in formatted_rows if row)


class OCRHandler:
    def __init__(self):
        self._engine = None
        self._engine_type = None
        self._init_engine()

    def _init_engine(self):
        """初始化OCR引擎"""
        # 优先尝试 PaddleOCR
        try:
            from paddleocr import PaddleOCR
            # use_angle_cls 处理倒置文字，lang='ch' 中英文混合
            model_paths = _paddleocr_model_paths()
            self._engine = PaddleOCR(
                use_angle_cls=True,
                lang='ch',
                show_log=False,
                use_gpu=False,  # 默认CPU，有GPU自动切换
                enable_mkldnn=False,
                **model_paths,
            )
            self._engine_type = 'paddle'
            logger.info("✅ OCR引擎: PaddleOCR 初始化成功")
            return
        except ImportError:
            logger.warning("PaddleOCR 未安装，尝试 pytesseract...")
        except Exception as e:
            logger.warning(f"PaddleOCR 初始化失败: {e}，尝试 pytesseract...")

        # 回退到 pytesseract
        try:
            import pytesseract
            from PIL import Image
            # 验证 tesseract 可用
            pytesseract.get_tesseract_version()
            self._engine = pytesseract
            self._engine_type = 'tesseract'
            logger.info("✅ OCR引擎: pytesseract 初始化成功")
            return
        except Exception as e:
            logger.warning(f"pytesseract 不可用: {e}")

        logger.error("❌ 未找到可用OCR引擎，图片文案将为空。请安装 paddleocr 或 pytesseract。")

    def extract_text(self, image_path: str) -> str:
        """提取图片中的文字"""
        if not self._engine:
            return ''

        image_path = str(image_path)
        if not os.path.exists(image_path):
            return ''

        try:
            if self._engine_type == 'paddle':
                return self._extract_paddle(image_path)
            elif self._engine_type == 'tesseract':
                return self._extract_tesseract(image_path)
        except Exception as e:
            logger.debug(f"OCR失败 [{image_path}]: {e}")

        return ''

    def _extract_paddle(self, image_path: str) -> str:
        """使用 PaddleOCR 提取文字"""
        result = self._engine.ocr(image_path, cls=True)
        if not result or not result[0]:
            return ''
        return format_ocr_lines_with_layout(result[0])

        lines = []
        for line in result[0]:
            if line and len(line) >= 2:
                text_info = line[1]
                if isinstance(text_info, (list, tuple)) and len(text_info) >= 1:
                    text = str(text_info[0]).strip()
                    confidence = float(text_info[1]) if len(text_info) > 1 else 1.0
                    # 过滤低置信度文字
                    if text and confidence >= 0.6:
                        lines.append(text)

        return ' '.join(lines)

    def _extract_tesseract(self, image_path: str) -> str:
        """使用 pytesseract 提取文字"""
        from PIL import Image
        import pytesseract

        img = Image.open(image_path)
        # 中英文混合识别
        text = pytesseract.image_to_string(
            img,
            lang='chi_sim+eng',
            config='--psm 6'
        )
        # 清理多余空行
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        return '\n'.join(lines)
