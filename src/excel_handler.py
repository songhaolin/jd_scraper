# -*- coding: utf-8 -*-
"""
Excel 读写模块
- 读取输入URL列表
- 输出结果（id + 第N屏文案）
"""

from pathlib import Path
from typing import List, Dict

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
import pandas as pd

from src.logger import setup_logger

logger = setup_logger()


class ExcelHandler:

    def read_urls(self, excel_path: Path, col_name: str = 'url') -> List[str]:
        """从Excel读取URL列表"""
        df = pd.read_excel(excel_path, dtype=str)
        df.columns = [c.strip().lower() for c in df.columns]
        col_name = col_name.strip().lower()

        # 查找URL列（支持模糊匹配）
        matched_col = None
        if col_name in df.columns:
            matched_col = col_name
        else:
            for c in df.columns:
                if 'url' in c or 'link' in c or '链接' in c or '地址' in c:
                    matched_col = c
                    break
            # 最后尝试第一列
            if not matched_col and len(df.columns) > 0:
                matched_col = df.columns[0]

        if not matched_col:
            logger.error("Excel中未找到URL列")
            return []

        urls = df[matched_col].dropna().tolist()
        urls = [u.strip() for u in urls if isinstance(u, str) and u.strip().startswith('http')]
        logger.info(f"从列 '{matched_col}' 读取到 {len(urls)} 条有效URL")
        return urls

    def write_result(self, results: List[Dict], output_path: Path):
        """
        写出结果Excel
        表头: id | 第一屏 | 第二屏 | ... | 第N屏
        数据: 商品ID | OCR文案 | ...
        """
        if not results:
            logger.warning("没有结果可写出")
            return

        # 计算最大屏数
        max_screens = max(len(r['images']) for r in results) if results else 0

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = '详情图文案'

        # ---- 样式定义 ----
        header_font = Font(name='Arial', bold=True, color='FFFFFF', size=11)
        header_fill = PatternFill('solid', start_color='1F4E79')
        center_align = Alignment(horizontal='center', vertical='center', wrap_text=True)
        left_align = Alignment(horizontal='left', vertical='top', wrap_text=True)
        thin = Side(style='thin', color='CCCCCC')
        border = Border(left=thin, right=thin, top=thin, bottom=thin)

        # ---- 写表头 ----
        headers = ['id'] + [f'第{self._num_to_chinese(i)}屏' for i in range(1, max_screens + 1)]
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center_align
            cell.border = border

        # ---- 写数据行 ----
        alt_fill = PatternFill('solid', start_color='EBF3FB')
        for row_idx, result in enumerate(results, start=2):
            fill = alt_fill if row_idx % 2 == 0 else PatternFill()

            # id 列
            id_cell = ws.cell(row=row_idx, column=1, value=result['product_id'])
            id_cell.font = Font(name='Arial', size=10, bold=True)
            id_cell.alignment = center_align
            id_cell.border = border
            id_cell.fill = fill

            # 各屏文案列
            img_map = {img['screen_no']: img['text'] for img in result['images']}
            for screen_no in range(1, max_screens + 1):
                text = img_map.get(screen_no, '')
                cell = ws.cell(row=row_idx, column=screen_no + 1, value=text)
                cell.font = Font(name='Arial', size=10)
                cell.alignment = left_align
                cell.border = border
                cell.fill = fill

        # ---- 列宽 ----
        ws.column_dimensions['A'].width = 18
        for i in range(2, len(headers) + 1):
            col_letter = openpyxl.utils.get_column_letter(i)
            ws.column_dimensions[col_letter].width = 40

        # 首行冻结
        ws.freeze_panes = 'B2'

        # ---- 附加：商品目录Sheet ----
        ws2 = wb.create_sheet('商品目录')
        dir_headers = ['商品ID', '商品名称', '图片数量', '本地目录', '原始URL']
        for col_idx, h in enumerate(dir_headers, 1):
            cell = ws2.cell(row=1, column=col_idx, value=h)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center_align
            cell.border = border

        for row_idx, result in enumerate(results, 2):
            row_data = [
                result['product_id'],
                result['product_name'],
                len(result['images']),
                result['product_dir'],
                result['url'],
            ]
            for col_idx, val in enumerate(row_data, 1):
                cell = ws2.cell(row=row_idx, column=col_idx, value=val)
                cell.font = Font(name='Arial', size=10)
                cell.alignment = left_align
                cell.border = border

        ws2.column_dimensions['A'].width = 16
        ws2.column_dimensions['B'].width = 40
        ws2.column_dimensions['C'].width = 10
        ws2.column_dimensions['D'].width = 50
        ws2.column_dimensions['E'].width = 60

        output_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(output_path)
        logger.info(f"结果Excel已保存: {output_path}")

    @staticmethod
    def _num_to_chinese(n: int) -> str:
        """数字转中文序数（1→一，11→十一）"""
        digits = ['零', '一', '二', '三', '四', '五', '六', '七', '八', '九', '十']
        if n <= 10:
            return digits[n]
        if n < 20:
            return '十' + (digits[n % 10] if n % 10 != 0 else '')
        if n < 100:
            tens = digits[n // 10]
            ones = digits[n % 10]
            return tens + '十' + (ones if n % 10 != 0 else '')
        return str(n)