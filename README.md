# 京东商品详情图爬取工具

> 自动爬取京东商品详情图，提取各屏OCR文案，输出结构化Excel报告

---

## 功能特性

| 功能 | 说明 |
|------|------|
| 单URL爬取 | 直接输入京东商品链接 |
| Excel批量导入 | 支持上千条URL批量处理 |
| Playwright爬取 | 处理懒加载，成功率高 |
| PaddleOCR识别 | 中英文混合识别，置信度过滤 |
| 按屏命名存图 | 第01屏.jpg / 第02屏.jpg ... |
| 结果Excel输出 | id + 第一屏文案 + 第N屏文案 |
| 图形界面 | 双击 .exe 即可使用，无需命令行 |

---

## 目录结构

```
jd_scraper/
├── main.py              # CLI 命令行入口
├── gui.py               # GUI 图形界面入口（推荐）
├── jd_scraper.spec      # PyInstaller 打包配置
├── build.bat            # Windows 一键打包脚本
├── requirements.txt     # 依赖清单
├── src/
│   ├── scraper.py       # 爬虫核心（Playwright）
│   ├── ocr_handler.py   # OCR 识别（PaddleOCR）
│   ├── excel_handler.py # Excel 读写
│   └── logger.py        # 日志模块
├── output/              # 图片输出目录（自动创建）
│   └── 商品名称_ID/
│       ├── 第01屏.jpg
│       ├── 第02屏.jpg
│       └── ...
├── result.xlsx          # 结果Excel（自动生成）
└── logs/                # 运行日志
```

---

## 快速开始

### 方式一：直接运行（开发/调试）

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 安装 Playwright 浏览器
playwright install chromium

# 3a. 启动 GUI 界面
python gui.py

# 3b. 或使用命令行（单URL）
python main.py --url "https://item.jd.com/100012345678.html"

# 3c. 命令行（Excel批量）
python main.py --excel urls.xlsx --url-col url --workers 3
```

### 方式二：打包成 exe（推荐交付给非技术人员）

```bash
# Windows 一键打包
build.bat

# 打包完成后，将整个目录发给用户：
# dist/京东详情图爬取工具/
#   ├── 京东详情图爬取工具.exe   ← 双击运行
#   ├── ms-playwright/           ← 浏览器（已内置）
#   └── ...
```

---

## 输入Excel格式

Excel 文件中需要有一列包含京东商品URL，列名默认为 `url`（不区分大小写）：

| url |
|-----|
| https://item.jd.com/100012345678.html |
| https://item.jd.com/100098765432.html |

> 支持列名：url / URL / link / 链接 / 地址（自动模糊匹配）

---

## 输出说明

### 图片目录
```
output/
└── 华为Mate60Pro手机_100012345678/
    ├── 第01屏.jpg
    ├── 第02屏.jpg
    ├── 第03屏.jpg
    └── ...
```

### 结果Excel（result.xlsx）

**Sheet1 - 详情图文案：**

| id | 第一屏 | 第二屏 | 第三屏 | ... |
|----|--------|--------|--------|-----|
| 100012345678 | 旗舰性能，全场景覆盖... | 超感知影像系统... | 超长续航... | ... |

**Sheet2 - 商品目录：**

| 商品ID | 商品名称 | 图片数量 | 本地目录 | 原始URL |
|--------|----------|----------|----------|---------|
| ... | ... | ... | ... | ... |

---

## 命令行参数说明

```
usage: main.py [-h] (--url URL | --excel EXCEL) [--url-col URL_COL]
               [--output OUTPUT] [--result RESULT]
               [--headless] [--workers WORKERS]

参数：
  --url         单个京东商品URL
  --excel       Excel文件路径（包含URL列表）
  --url-col     Excel中URL列名（默认: url）
  --output      图片输出目录（默认: ./output）
  --result      结果Excel路径（默认: ./result.xlsx）
  --headless    无头模式运行（默认开启）
  --workers     并发数量（默认: 2，建议不超过3避免被封）
```

---

## 注意事项

1. **反爬风险**：并发数建议设置为 1-2，请求间隔已内置随机延迟
2. **登录状态**：京东部分商品需要登录才能查看完整详情图，可在 `scraper.py` 中配置 Cookie
3. **OCR准确率**：图片中含有艺术字/特效字时识别率会降低，建议人工复核
4. **打包大小**：含 PaddleOCR + Playwright 的 exe 包约 500MB-1GB，属正常范围
5. **首次启动**：PaddleOCR 首次运行会自动下载模型文件（约 8MB），需要联网

---

## 常见问题

**Q: 爬取到的图片数量很少？**
A: 可能是京东反爬机制触发，尝试：关闭无头模式（可看到浏览器）、减少并发数、添加 Cookie

**Q: OCR文案为空？**
A: 检查 PaddleOCR 是否正确安装：`pip install paddleocr paddlepaddle`

**Q: exe 双击无反应？**
A: 查看同目录下 `logs/` 文件夹中的日志文件排查原因

**Q: 如何添加登录 Cookie？**
A: 在 `scraper.py` 的 `_scrape_product` 方法中，`new_context` 参数添加：
```python
storage_state={"cookies": [{"name": "...", "value": "...", "domain": ".jd.com", ...}]}
```