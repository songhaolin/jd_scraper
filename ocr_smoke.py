import traceback

try:
    from paddleocr import PaddleOCR
    print("DIRECT_IMPORT=ok", PaddleOCR)
except Exception:
    print("DIRECT_IMPORT=failed")
    traceback.print_exc()

from src.ocr_handler import OCRHandler
handler = OCRHandler()
print(f"OCR_ENGINE={handler._engine_type}")
