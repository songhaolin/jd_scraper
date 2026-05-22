# -*- coding: utf-8 -*-
"""
GUI 界面入口（双击运行）
使用 tkinter 提供可视化操作界面，适合非技术用户
"""

import sys
import os
import asyncio
import threading
import subprocess
import runpy
from pathlib import Path

if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
    RESOURCE_DIR = Path(getattr(sys, '_MEIPASS', BASE_DIR))
else:
    BASE_DIR = Path(__file__).parent
    RESOURCE_DIR = BASE_DIR

sys.path.insert(0, str(BASE_DIR))

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

from src.runtime import configure_playwright_browsers_path, default_result_path, ensure_stdio

configure_playwright_browsers_path(BASE_DIR, getattr(sys, 'frozen', False))
ensure_stdio()

from src.scraper import JDScraper
from src.excel_handler import ExcelHandler


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('商品详情图爬取工具 v1.1')
        self.geometry('780x620')
        self.resizable(True, True)
        self.configure(bg='#F5F7FA')
        self._running = False
        self._build_ui()

    def _build_ui(self):
        # ---- 标题 ----
        title_frame = tk.Frame(self, bg='#1F4E79', pady=12)
        title_frame.pack(fill='x')
        tk.Label(title_frame, text='🛒 商品详情图爬取工具',
                 font=('Arial', 16, 'bold'), fg='white', bg='#1F4E79').pack()
        tk.Label(title_frame, text='支持京东/天猫链接 | 单URL输入 / Excel批量导入 | OCR文案提取',
                 font=('Arial', 9), fg='#BDD7EE', bg='#1F4E79').pack()

        # ---- 主内容 ----
        main = tk.Frame(self, bg='#F5F7FA', padx=20, pady=10)
        main.pack(fill='both', expand=True)

        # 模式选择
        mode_frame = tk.LabelFrame(main, text='输入方式', bg='#F5F7FA',
                                   font=('Arial', 10, 'bold'), pady=8, padx=10)
        mode_frame.pack(fill='x', pady=(0, 8))

        self.mode = tk.StringVar(value='url')
        tk.Radiobutton(mode_frame, text='单个URL', variable=self.mode, value='url',
                       bg='#F5F7FA', command=self._toggle_mode).pack(side='left')
        tk.Radiobutton(mode_frame, text='Excel批量导入', variable=self.mode, value='excel',
                       bg='#F5F7FA', command=self._toggle_mode).pack(side='left', padx=20)

        # URL输入
        self.url_frame = tk.Frame(main, bg='#F5F7FA')
        self.url_frame.pack(fill='x', pady=4)
        tk.Label(self.url_frame, text='商品URL:', bg='#F5F7FA', width=10,
                 anchor='w').pack(side='left')
        self.url_var = tk.StringVar()
        tk.Entry(self.url_frame, textvariable=self.url_var, font=('Arial', 10),
                 width=65).pack(side='left', padx=5)

        # Excel输入
        self.excel_frame = tk.Frame(main, bg='#F5F7FA')
        tk.Label(self.excel_frame, text='Excel文件:', bg='#F5F7FA', width=10,
                 anchor='w').pack(side='left')
        self.excel_var = tk.StringVar()
        tk.Entry(self.excel_frame, textvariable=self.excel_var, font=('Arial', 10),
                 width=52).pack(side='left', padx=5)
        tk.Button(self.excel_frame, text='浏览...', command=self._browse_excel,
                  bg='#2E75B6', fg='white', relief='flat', padx=8).pack(side='left')

        tk.Label(self.excel_frame, text='URL列名:', bg='#F5F7FA').pack(side='left', padx=(10, 2))
        self.col_var = tk.StringVar(value='url')
        tk.Entry(self.excel_frame, textvariable=self.col_var, width=10).pack(side='left')

        # 输出目录
        out_frame = tk.Frame(main, bg='#F5F7FA')
        out_frame.pack(fill='x', pady=4)
        tk.Label(out_frame, text='图片目录:', bg='#F5F7FA', width=10, anchor='w').pack(side='left')
        self.outdir_var = tk.StringVar(value=str(BASE_DIR / 'output'))
        tk.Entry(out_frame, textvariable=self.outdir_var, font=('Arial', 10),
                 width=52).pack(side='left', padx=5)
        tk.Button(out_frame, text='浏览...', command=self._browse_outdir,
                  bg='#2E75B6', fg='white', relief='flat', padx=8).pack(side='left')

        # 结果Excel
        res_frame = tk.Frame(main, bg='#F5F7FA')
        res_frame.pack(fill='x', pady=4)
        tk.Label(res_frame, text='结果Excel:', bg='#F5F7FA', width=10, anchor='w').pack(side='left')
        self.result_var = tk.StringVar(value=str(default_result_path(BASE_DIR)))
        tk.Entry(res_frame, textvariable=self.result_var, font=('Arial', 10),
                 width=52).pack(side='left', padx=5)
        tk.Button(res_frame, text='浏览...', command=self._browse_result,
                  bg='#2E75B6', fg='white', relief='flat', padx=8).pack(side='left')

        # 选项
        opt_frame = tk.Frame(main, bg='#F5F7FA')
        opt_frame.pack(fill='x', pady=4)
        tk.Label(opt_frame, text='并发数:', bg='#F5F7FA').pack(side='left')
        self.workers_var = tk.IntVar(value=2)
        ttk.Spinbox(opt_frame, from_=1, to=5, textvariable=self.workers_var,
                    width=4).pack(side='left', padx=5)
        self.headless_var = tk.BooleanVar(value=True)
        tk.Checkbutton(opt_frame, text='无头模式（后台运行浏览器）',
                       variable=self.headless_var, bg='#F5F7FA').pack(side='left', padx=20)

        # 按钮组
        btn_frame = tk.Frame(main, bg='#F5F7FA')
        btn_frame.pack(fill='x', pady=10)
        self.start_btn = tk.Button(btn_frame, text='▶  开始执行', command=self._start,
                                   bg='#1F4E79', fg='white', font=('Arial', 11, 'bold'),
                                   relief='flat', padx=20, pady=6, cursor='hand2')
        self.start_btn.pack(side='left')
        tk.Button(btn_frame, text='✕  停止', command=self._stop,
                  bg='#C00000', fg='white', font=('Arial', 11),
                  relief='flat', padx=20, pady=6, cursor='hand2').pack(side='left', padx=10)
        tk.Button(btn_frame, text='📂 打开输出目录', command=self._open_output,
                  bg='#70AD47', fg='white', font=('Arial', 11),
                  relief='flat', padx=20, pady=6, cursor='hand2').pack(side='left')
        tk.Button(btn_frame, text='🔐 初始化天猫会话', command=self._init_tmall_session,
                  bg='#ED7D31', fg='white', font=('Arial', 11),
                  relief='flat', padx=20, pady=6, cursor='hand2').pack(side='left', padx=10)

        # 进度条
        self.progress = ttk.Progressbar(main, mode='indeterminate')
        self.progress.pack(fill='x', pady=(0, 6))

        # 日志区域
        log_frame = tk.LabelFrame(main, text='运行日志', bg='#F5F7FA',
                                  font=('Arial', 10, 'bold'))
        log_frame.pack(fill='both', expand=True)
        self.log_text = scrolledtext.ScrolledText(
            log_frame, height=12, font=('Consolas', 9),
            bg='#1E1E1E', fg='#D4D4D4', insertbackground='white',
            state='disabled'
        )
        self.log_text.pack(fill='both', expand=True, padx=4, pady=4)

        self._toggle_mode()
        self._redirect_logger()

    def _toggle_mode(self):
        if self.mode.get() == 'url':
            self.url_frame.pack(fill='x', pady=4)
            self.excel_frame.pack_forget()
        else:
            self.url_frame.pack_forget()
            self.excel_frame.pack(fill='x', pady=4)

    def _browse_excel(self):
        path = filedialog.askopenfilename(filetypes=[('Excel', '*.xlsx *.xls')])
        if path:
            self.excel_var.set(path)

    def _browse_outdir(self):
        path = filedialog.askdirectory()
        if path:
            self.outdir_var.set(path)

    def _browse_result(self):
        path = filedialog.asksaveasfilename(
            defaultextension='.xlsx', filetypes=[('Excel', '*.xlsx')])
        if path:
            self.result_var.set(path)

    def _open_output(self):
        p = self.outdir_var.get()
        if sys.platform == 'win32':
            os.startfile(p)
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', p])
        else:
            subprocess.Popen(['xdg-open', p])

    def _init_tmall_session(self):
        if getattr(sys, 'frozen', False):
            subprocess.Popen([sys.executable, '--init-tmall-session'], cwd=str(BASE_DIR))
        else:
            script = BASE_DIR / 'tools' / 'init_tmall_session.py'
            if not script.exists():
                messagebox.showerror('错误', f'未找到脚本:\n{script}')
                return
            subprocess.Popen([sys.executable, str(script)], cwd=str(BASE_DIR))
        messagebox.showinfo(
            '天猫会话初始化',
            '已打开天猫会话浏览器。\n请在浏览器中完成登录/验证码。\n完成后直接关闭浏览器窗口，工具会自动保存会话。'
        )

    def _redirect_logger(self):
        import logging
        from src.logger import setup_logger
        log = setup_logger()

        class GUIHandler(logging.Handler):
            def __init__(self, widget):
                super().__init__()
                self.widget = widget

            def emit(self, record):
                msg = self.format(record)
                color_map = {
                    'ERROR': '#F48771',
                    'WARNING': '#FFCC02',
                    'INFO': '#D4D4D4',
                    'DEBUG': '#858585',
                }
                color = color_map.get(record.levelname, '#D4D4D4')
                record_tag = f'tag_{id(msg)}'
                self.widget.after(0, self._write, msg, color, record_tag)

            def _write(self, msg, color, tag):
                self.widget.config(state='normal')
                self.widget.insert('end', msg + '\n', tag)
                self.widget.tag_config(tag, foreground=color)
                self.widget.see('end')
                self.widget.config(state='disabled')

        handler = GUIHandler(self.log_text)
        handler.setFormatter(logging.Formatter(
            '[%(asctime)s] %(levelname)s - %(message)s', datefmt='%H:%M:%S'))
        log.addHandler(handler)

    def _start(self):
        if self._running:
            return
        self._running = True
        self.start_btn.config(state='disabled')
        self.progress.start()

        def run():
            from src.logger import setup_logger
            logger = setup_logger()
            try:
                asyncio.run(self._execute())
            except Exception:
                logger.exception("GUI worker failed")
                self.after(0, self._failed)
                return
            self.after(0, self._done)

        threading.Thread(target=run, daemon=True).start()

    def _stop(self):
        self._running = False
        self.progress.stop()
        self.start_btn.config(state='normal')

    def _done(self):
        self._running = False
        self.progress.stop()
        self.start_btn.config(state='normal')
        messagebox.showinfo('完成', f'处理完毕！\n结果已保存到:\n{self.result_var.get()}')

    def _failed(self):
        self._running = False
        self.progress.stop()
        self.start_btn.config(state='normal')
        messagebox.showerror('错误', '任务执行失败，请查看运行日志。')

    async def _execute(self):
        from src.logger import setup_logger
        logger = setup_logger()

        mode = self.mode.get()
        output_dir = Path(self.outdir_var.get())
        result_path = Path(self.result_var.get())

        urls = []
        if mode == 'url':
            u = self.url_var.get().strip()
            if not u:
                messagebox.showerror('错误', '请输入商品URL')
                return
            urls = [u]
        else:
            ep = self.excel_var.get().strip()
            if not ep or not Path(ep).exists():
                messagebox.showerror('错误', '请选择有效的Excel文件')
                return
            handler = ExcelHandler()
            urls = handler.read_urls(Path(ep), col_name=self.col_var.get())

        if not urls:
            messagebox.showerror('错误', '未找到有效URL')
            return

        scraper = JDScraper(
            output_dir=output_dir,
            headless=self.headless_var.get(),
            workers=self.workers_var.get()
        )
        results = await scraper.run(urls)

        handler = ExcelHandler()
        handler.write_result(results, result_path)


if __name__ == '__main__':
    if '--init-tmall-session' in sys.argv:
        runpy.run_path(str(RESOURCE_DIR / 'tools' / 'init_tmall_session.py'), run_name='__main__')
    else:
        app = App()
        app.mainloop()
