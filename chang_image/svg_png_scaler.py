#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SVG/PNG 批量缩放工具
- SVG 文件：将 width/height 的 pt 数值缩小 10 倍
- PNG 图片：缩小 8 倍但保持画质
支持递归扫描子文件夹，美观的 Apple 风格 UI
"""

import os
import sys
import re
import threading
import time
import concurrent.futures
from pathlib import Path
from tkinter import *
from tkinter import ttk, filedialog, messagebox
from tkinter.scrolledtext import ScrolledText
import queue
from threading import Lock
import xml.etree.ElementTree as ET

# 图片处理库
try:
    from PIL import Image, ImageFilter
    PIL_AVAILABLE = True
    
    print("✅ PIL/Pillow 已加载，支持高质量图片缩放")
except ImportError:
    PIL_AVAILABLE = False
    print("⚠️ 未检测到 PIL/Pillow，请安装: pip install Pillow")

class SVGPNGScaler:
    def __init__(self, root):
        self.root = root
        self.root.title("SVG/PNG 批量缩放工具 - Apple 设计风格")
        self.root.geometry("900x700")
        self.root.configure(bg='#f5f5f7')
        
        # 设置 Apple 风格
        self.setup_apple_styles()
        
        # 文件处理配置
        self.selected_folder = ""
        self.svg_files = []
        self.png_files = []
        
        # 缩放参数
        self.svg_scale_factor = 0.1  # SVG 缩小 10 倍
        self.png_scale_factor = 0.125  # PNG 缩小 8 倍
        
        # 处理统计 - 使用锁保护
        self.stats_lock = Lock()
        self.total_files = 0
        self.processed_files = 0
        self.failed_files = 0
        self.processing_files = 0
        
        # 多线程配置
        self.max_workers = 8
        self.executor = None
        self.futures = []
        
        # 线程控制
        self.is_processing = False
        self.log_queue = queue.Queue()
        
        # 创建界面
        self.create_widgets()
        
        # 检查依赖
        self.check_dependencies()
        
        # 启动日志更新线程（延迟启动，避免初始化冲突）
        self.root.after(100, self.update_log)
        
        # 统计信息
        self.skipped_png_no_svg = 0      # 因目录无SVG跳过的PNG
        self.skipped_png_underscore = 0  # 因文件名含下划线跳过的PNG
    
    def setup_apple_styles(self):
        """设置 Apple 风格样式"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Apple 风格颜色
        self.colors = {
            'primary': '#007AFF',      # Apple 蓝
            'secondary': '#34C759',    # Apple 绿
            'warning': '#FF9500',      # Apple 橙
            'error': '#FF3B30',        # Apple 红
            'text_primary': '#1D1D1F', # 主文本
            'text_secondary': '#86868B', # 次要文本
            'background': '#f5f5f7',   # 背景色
            'surface': '#FFFFFF',      # 表面色
            'border': '#D1D1D6'        # 边框色
        }
        
        # 配置样式
        style.configure('Title.TLabel', 
                       font=('SF Pro Display', 24, 'bold'), 
                       background=self.colors['background'], 
                       foreground=self.colors['text_primary'])
        
        style.configure('Heading.TLabel', 
                       font=('SF Pro Text', 13, 'bold'), 
                       background=self.colors['background'], 
                       foreground=self.colors['text_primary'])
        
        style.configure('Body.TLabel', 
                       font=('SF Pro Text', 11), 
                       background=self.colors['background'], 
                       foreground=self.colors['text_secondary'])
        
        style.configure('Success.TLabel', 
                       font=('SF Pro Text', 11), 
                       background=self.colors['background'], 
                       foreground=self.colors['secondary'])
        
        style.configure('Error.TLabel', 
                       font=('SF Pro Text', 11), 
                       background=self.colors['background'], 
                       foreground=self.colors['error'])
        
        style.configure('Warning.TLabel', 
                       font=('SF Pro Text', 11), 
                       background=self.colors['background'], 
                       foreground=self.colors['warning'])
        
        style.configure('Primary.TLabel', 
                       font=('SF Pro Text', 11, 'bold'), 
                       background=self.colors['background'], 
                       foreground=self.colors['primary'])
    
    def create_widgets(self):
        """创建 Apple 风格界面组件"""
        # 主标题区域
        self.create_header_section()
        
        # 功能说明区域
        self.create_info_section()
        
        # 文件夹选择区域
        self.create_folder_section()
        
        # 缩放参数配置区域
        self.create_parameters_section()
        
        # 控制按钮区域
        self.create_control_section()
        
        # 进度显示区域
        self.create_progress_section()
        
        # 日志输出区域
        self.create_log_section()
    
    def create_header_section(self):
        """创建标题区域"""
        header_frame = Frame(self.root, bg=self.colors['background'], pady=20)
        header_frame.pack(fill=X)
        
        # 主标题
        title_label = ttk.Label(header_frame, 
                               text="📐 SVG/PNG 批量缩放工具", 
                               style='Title.TLabel')
        title_label.pack()
        
        # 副标题
        subtitle_label = ttk.Label(header_frame, 
                                  text="Apple 设计风格 • 高质量缩放 • 批量处理", 
                                  style='Body.TLabel')
        subtitle_label.pack(pady=(5, 0))
    
    def create_info_section(self):
        """创建功能说明区域"""
        info_frame = Frame(self.root, bg=self.colors['surface'], relief=FLAT, bd=1)
        info_frame.pack(fill=X, padx=20, pady=10)
        
        # 内边距框架
        inner_frame = Frame(info_frame, bg=self.colors['surface'], pady=15, padx=20)
        inner_frame.pack(fill=X)
        
        ttk.Label(inner_frame, text="🎯 功能特性", style='Heading.TLabel').pack(anchor=W)
        
        features = [
            "📄 SVG 文件：自动识别 width/height 的 pt 数值，精确缩小 10 倍",
            "🖼️ PNG 图片：使用高质量算法缩小 8 倍，保持清晰度",
            "🔍 智能过滤：PNG 只在有 SVG 的目录处理，跳过含下划线文件",
            "🔄 直接替换：处理完成后直接替换原文件，保持文件名不变",
            "📁 递归扫描：自动扫描所有子文件夹中的目标文件",
            "⚡ 多线程处理：8 线程并发，快速完成批量操作",
            "💾 安全备份：可选择处理前自动备份原文件"
        ]
        
        for i, feature in enumerate(features):
            feature_label = ttk.Label(inner_frame, text=feature, style='Body.TLabel')
            feature_label.pack(anchor=W, pady=(3 if i > 0 else 8, 0))
    
    def create_folder_section(self):
        """创建文件夹选择区域"""
        folder_frame = Frame(self.root, bg=self.colors['surface'], relief=FLAT, bd=1)
        folder_frame.pack(fill=X, padx=20, pady=10)
        
        inner_frame = Frame(folder_frame, bg=self.colors['surface'], pady=15, padx=20)
        inner_frame.pack(fill=X)
        
        ttk.Label(inner_frame, text="📁 选择目标文件夹", style='Heading.TLabel').pack(anchor=W)
        
        # 文件夹选择行
        folder_row = Frame(inner_frame, bg=self.colors['surface'])
        folder_row.pack(fill=X, pady=(10, 0))
        
        self.folder_var = StringVar()
        folder_entry = ttk.Entry(folder_row, textvariable=self.folder_var, 
                                font=('SF Pro Text', 11), width=60, state='readonly')
        folder_entry.pack(side=LEFT, fill=X, expand=True)
        
        # Apple 风格按钮
        select_button = Button(folder_row, text="选择文件夹", 
                              font=('SF Pro Text', 11, 'bold'),
                              bg=self.colors['primary'], fg='white',
                              relief=FLAT, padx=20, pady=8,
                              cursor='hand2',
                              command=self.browse_folder)
        select_button.pack(side=RIGHT, padx=(10, 0))
        
        # 文件统计显示
        self.file_stats_label = ttk.Label(inner_frame, 
                                         text="请选择包含 SVG/PNG 文件的文件夹", 
                                         style='Body.TLabel')
        self.file_stats_label.pack(anchor=W, pady=(8, 0))
    
    def create_parameters_section(self):
        """创建缩放参数配置区域"""
        params_frame = Frame(self.root, bg=self.colors['surface'], relief=FLAT, bd=1)
        params_frame.pack(fill=X, padx=20, pady=10)
        
        inner_frame = Frame(params_frame, bg=self.colors['surface'], pady=15, padx=20)
        inner_frame.pack(fill=X)
        
        ttk.Label(inner_frame, text="⚙️ 缩放参数配置", style='Heading.TLabel').pack(anchor=W)
        
        # 参数配置网格
        params_grid = Frame(inner_frame, bg=self.colors['surface'])
        params_grid.pack(fill=X, pady=(10, 0))
        
        # SVG 缩放配置
        svg_frame = Frame(params_grid, bg=self.colors['surface'])
        svg_frame.pack(fill=X, pady=5)
        
        ttk.Label(svg_frame, text="📄 SVG 缩放倍数:", style='Body.TLabel').pack(side=LEFT)
        
        self.svg_scale_var = StringVar(value="0.1")
        svg_scale_entry = ttk.Entry(svg_frame, textvariable=self.svg_scale_var, 
                                   width=10, font=('SF Pro Text', 11))
        svg_scale_entry.pack(side=LEFT, padx=(10, 5))
        
        ttk.Label(svg_frame, text="(0.1 = 缩小10倍)", style='Body.TLabel').pack(side=LEFT)
        
        # PNG 缩放配置
        png_frame = Frame(params_grid, bg=self.colors['surface'])
        png_frame.pack(fill=X, pady=5)
        
        ttk.Label(png_frame, text="🖼️ PNG 缩放倍数:", style='Body.TLabel').pack(side=LEFT)
        
        self.png_scale_var = StringVar(value="0.125")
        png_scale_entry = ttk.Entry(png_frame, textvariable=self.png_scale_var, 
                                   width=10, font=('SF Pro Text', 11))
        png_scale_entry.pack(side=LEFT, padx=(10, 5))
        
        ttk.Label(png_frame, text="(0.125 = 缩小8倍)", style='Body.TLabel').pack(side=LEFT)
        
        # 质量选项
        quality_frame = Frame(params_grid, bg=self.colors['surface'])
        quality_frame.pack(fill=X, pady=10)
        
        self.high_quality_var = BooleanVar(value=True)
        quality_check = ttk.Checkbutton(quality_frame, 
                                       text="🎨 启用高质量缩放算法 (Lanczos)", 
                                       variable=self.high_quality_var)
        quality_check.pack(side=LEFT)
        
        self.backup_var = BooleanVar(value=True)
        backup_check = ttk.Checkbutton(quality_frame, 
                                      text="💾 处理前备份原文件", 
                                      variable=self.backup_var)
        backup_check.pack(side=LEFT, padx=(20, 0))
    
    def create_control_section(self):
        """创建控制按钮区域"""
        control_frame = Frame(self.root, bg=self.colors['background'], pady=15)
        control_frame.pack(fill=X)
        
        # 按钮容器
        button_container = Frame(control_frame, bg=self.colors['background'])
        button_container.pack()
        
        # 开始处理按钮
        self.start_button = Button(button_container, 
                                  text="🚀 开始批量缩放", 
                                  font=('SF Pro Text', 13, 'bold'),
                                  bg=self.colors['secondary'], fg='white',
                                  relief=FLAT, padx=30, pady=12,
                                  cursor='hand2',
                                  command=self.start_processing)
        self.start_button.pack(side=LEFT, padx=5)
        
        # 停止按钮
        self.stop_button = Button(button_container, 
                                 text="⏹️ 停止处理", 
                                 font=('SF Pro Text', 13, 'bold'),
                                 bg=self.colors['error'], fg='white',
                                 relief=FLAT, padx=30, pady=12,
                                 cursor='hand2', state=DISABLED,
                                 command=self.stop_processing)
        self.stop_button.pack(side=LEFT, padx=5)
        
        # 清空日志按钮
        clear_button = Button(button_container, 
                             text="🗑️ 清空日志", 
                             font=('SF Pro Text', 11),
                             bg=self.colors['background'], 
                             fg=self.colors['text_secondary'],
                             relief=FLAT, padx=20, pady=8,
                             cursor='hand2',
                             command=self.clear_log)
        clear_button.pack(side=RIGHT, padx=(20, 0))
    
    def create_progress_section(self):
        """创建进度显示区域"""
        progress_frame = Frame(self.root, bg=self.colors['surface'], relief=FLAT, bd=1)
        progress_frame.pack(fill=X, padx=20, pady=10)
        
        inner_frame = Frame(progress_frame, bg=self.colors['surface'], pady=15, padx=20)
        inner_frame.pack(fill=X)
        
        ttk.Label(inner_frame, text="📊 处理进度", style='Heading.TLabel').pack(anchor=W)
        
        # 进度条
        self.progress_var = DoubleVar()
        progress_style = ttk.Style()
        progress_style.configure("Apple.Horizontal.TProgressbar",
                               background=self.colors['primary'],
                               troughcolor=self.colors['border'],
                               borderwidth=0, lightcolor=self.colors['primary'],
                               darkcolor=self.colors['primary'])
        
        self.progress_bar = ttk.Progressbar(inner_frame, 
                                           variable=self.progress_var,
                                           style="Apple.Horizontal.TProgressbar",
                                           maximum=100, length=500)
        self.progress_bar.pack(fill=X, pady=(10, 15))
        
        # 统计信息
        stats_frame = Frame(inner_frame, bg=self.colors['surface'])
        stats_frame.pack(fill=X)
        
        self.total_label = ttk.Label(stats_frame, text="总计: 0", style='Body.TLabel')
        self.total_label.pack(side=LEFT)
        
        self.success_label = ttk.Label(stats_frame, text="已处理: 0", style='Success.TLabel')
        self.success_label.pack(side=LEFT, padx=(20, 0))
        
        self.failed_label = ttk.Label(stats_frame, text="失败: 0", style='Error.TLabel')
        self.failed_label.pack(side=LEFT, padx=(20, 0))
        
        self.processing_label = ttk.Label(stats_frame, text="处理中: 0", style='Warning.TLabel')
        self.processing_label.pack(side=LEFT, padx=(20, 0))
        
        # 当前处理文件
        self.current_label = ttk.Label(inner_frame, text="", style='Primary.TLabel')
        self.current_label.pack(anchor=W, pady=(8, 0))
    
    def create_log_section(self):
        """创建日志输出区域"""
        log_frame = Frame(self.root, bg=self.colors['surface'], relief=FLAT, bd=1)
        log_frame.pack(fill=BOTH, expand=True, padx=20, pady=(10, 20))
        
        inner_frame = Frame(log_frame, bg=self.colors['surface'], pady=15, padx=20)
        inner_frame.pack(fill=BOTH, expand=True)
        
        ttk.Label(inner_frame, text="📝 处理日志", style='Heading.TLabel').pack(anchor=W)
        
        # 日志文本区域
        log_container = Frame(inner_frame, bg=self.colors['surface'])
        log_container.pack(fill=BOTH, expand=True, pady=(10, 0))
        
        self.log_text = ScrolledText(log_container, 
                                    height=8, 
                                    font=('SF Mono', 10),
                                    bg='#1E1E1E', fg='#D4D4D4',
                                    insertbackground='#D4D4D4',
                                    selectbackground='#264F78',
                                    relief=FLAT, bd=0)
        self.log_text.pack(fill=BOTH, expand=True)
        
        # 配置日志颜色 (VS Code 风格)
        self.log_text.tag_config('INFO', foreground='#D4D4D4')
        self.log_text.tag_config('SUCCESS', foreground='#4EC9B0')
        self.log_text.tag_config('ERROR', foreground='#F44747')
        self.log_text.tag_config('WARNING', foreground='#FFCC02')
        self.log_text.tag_config('PRIMARY', foreground='#569CD6')
    
    def check_dependencies(self):
        """检查依赖库"""
        if PIL_AVAILABLE:
            self.log_message("✅ PIL/Pillow 库已加载，支持高质量图片处理", "SUCCESS")
        else:
            self.log_message("⚠️ 未检测到 PIL/Pillow 库，PNG 处理功能受限", "WARNING")
            self.log_message("请安装: pip install Pillow", "INFO")
    
    def browse_folder(self):
        """选择目标文件夹"""
        folder = filedialog.askdirectory(title="选择包含 SVG/PNG 文件的文件夹")
        if folder:
            self.selected_folder = folder
            self.folder_var.set(folder)
            self.scan_files()
    
    def scan_files(self):
        """扫描 SVG 和 PNG 文件（智能过滤）"""
        if not self.selected_folder:
            return
        
        self.svg_files = []
        all_png_files = []
        folder_path = Path(self.selected_folder)
        
        # 第一步：收集所有 SVG 和 PNG 文件
        for file_path in folder_path.rglob("*"):
            if file_path.is_file():
                suffix = file_path.suffix.lower()
                if suffix == '.svg':
                    self.svg_files.append(file_path)
                elif suffix == '.png':
                    all_png_files.append(file_path)
        
        # 第二步：智能过滤 PNG 文件
        try:
            self.png_files = self.filter_png_files(all_png_files)
        except Exception as e:
            self.log_message(f"PNG 过滤过程出错: {str(e)}", "ERROR")
            self.png_files = []
        
        self.total_files = len(self.svg_files) + len(self.png_files)
        
        # 确保扫描完成后界面响应
        self.root.update_idletasks()
        
        if self.total_files > 0:
            # 更新统计文本，包含过滤信息
            if hasattr(self, 'skipped_png_no_svg') and (self.skipped_png_no_svg > 0 or self.skipped_png_underscore > 0):
                stats_text = (f"找到 {len(self.svg_files)} 个 SVG，{len(self.png_files)} 个 PNG "
                            f"(已过滤 {self.skipped_png_no_svg + self.skipped_png_underscore} 个PNG)")
            else:
                stats_text = f"找到 {len(self.svg_files)} 个 SVG 文件，{len(self.png_files)} 个 PNG 文件"
            
            self.file_stats_label.config(text=stats_text, style='Success.TLabel')
            self.log_message(f"📁 扫描完成：{stats_text}")
            
            # 控制台扫描结果
            print(f"\n📁 文件夹扫描完成:")
            print(f"   📄 SVG 文件: {len(self.svg_files)} 个")
            print(f"   🖼️ PNG 文件: {len(self.png_files)} 个 (智能过滤后)")
            print(f"   📊 总计: {self.total_files} 个文件")
            
            if hasattr(self, 'skipped_png_no_svg') and (self.skipped_png_no_svg > 0 or self.skipped_png_underscore > 0):
                print(f"   ⏭️ 跳过PNG: {self.skipped_png_no_svg + self.skipped_png_underscore} 个")
            
            if len(self.svg_files) > 0:
                print(f"   📄 SVG 示例: {self.svg_files[0].name}")
            if len(self.png_files) > 0:
                print(f"   🖼️ PNG 示例: {self.png_files[0].name}")
        else:
            self.file_stats_label.config(text="未找到符合条件的文件", style='Error.TLabel')
            self.log_message("📁 未在选择的文件夹中找到符合条件的目标文件", "WARNING")
            print(f"\n⚠️ 未找到符合条件的 SVG 或 PNG 文件: {self.selected_folder}")
            
            # 如果有被过滤的文件，显示原因
            if hasattr(self, 'skipped_png_no_svg') and (self.skipped_png_no_svg > 0 or self.skipped_png_underscore > 0):
                print(f"   💡 提示: 发现了 PNG 文件，但因过滤规则被跳过")
                print(f"   - 目录无SVG跳过: {self.skipped_png_no_svg} 个")
                print(f"   - 文件名含下划线跳过: {self.skipped_png_underscore} 个")
    
    def filter_png_files(self, all_png_files):
        """智能过滤 PNG 文件"""
        filtered_png_files = []
        self.skipped_png_no_svg = 0
        self.skipped_png_underscore = 0
        
        # 按目录分组处理 PNG 文件
        png_by_directory = {}
        for png_file in all_png_files:
            directory = png_file.parent
            if directory not in png_by_directory:
                png_by_directory[directory] = []
            png_by_directory[directory].append(png_file)
        
        # 为每个目录检查过滤规则
        for directory, png_files_in_dir in png_by_directory.items():
            # 检查该目录下是否有 SVG 文件
            svg_files_in_dir = [f for f in directory.glob("*.svg")]
            
            if not svg_files_in_dir:
                # 规则1：目录下没有 SVG 文件，跳过所有 PNG
                self.skipped_png_no_svg += len(png_files_in_dir)
                self.log_message(f"📁 跳过目录（无SVG）: {directory.name} - {len(png_files_in_dir)} 个PNG文件", "WARNING")
                continue
            
            # 检查每个 PNG 文件
            for png_file in png_files_in_dir:
                png_name = png_file.stem  # 文件名（不含扩展名）
                
                if '_' in png_name:
                    # 规则2：文件名包含下划线，跳过该 PNG
                    self.skipped_png_underscore += 1
                    self.log_message(f"📄 跳过下划线PNG: {png_file.name} (文件名含下划线)", "WARNING")
                else:
                    # 通过过滤，添加到处理列表
                    filtered_png_files.append(png_file)
        
        # 输出过滤统计
        total_png = len(all_png_files)
        filtered_count = len(filtered_png_files)
        
        if self.skipped_png_no_svg > 0 or self.skipped_png_underscore > 0:
            self.log_message(
                f"🔍 PNG过滤完成: 原始{total_png}个 → 处理{filtered_count}个 "
                f"(跳过无SVG目录:{self.skipped_png_no_svg}个, 跳过下划线:{self.skipped_png_underscore}个)", 
                "PRIMARY"
            )
            
            # 控制台过滤统计
            print(f"\n🔍 PNG 智能过滤结果:")
            print(f"   📊 原始 PNG 文件: {total_png} 个")
            print(f"   ✅ 通过过滤: {filtered_count} 个")
            print(f"   ⏭️ 跳过（目录无SVG）: {self.skipped_png_no_svg} 个")
            print(f"   ⏭️ 跳过（文件名含下划线）: {self.skipped_png_underscore} 个")
        
        return filtered_png_files
    
    def start_processing(self):
        """开始批量处理"""
        if not self.selected_folder or self.total_files == 0:
            messagebox.showerror("错误", "请先选择包含 SVG/PNG 文件的文件夹！")
            return
        
        # 获取缩放参数
        try:
            self.svg_scale_factor = float(self.svg_scale_var.get())
            self.png_scale_factor = float(self.png_scale_var.get())
            
            if not (0.01 <= self.svg_scale_factor <= 10):
                raise ValueError("SVG 缩放倍数超出范围")
            if not (0.01 <= self.png_scale_factor <= 10):
                raise ValueError("PNG 缩放倍数超出范围")
                
        except ValueError as e:
            messagebox.showerror("错误", f"请输入有效的缩放参数！\n{str(e)}")
            return
        
        # 重置统计
        with self.stats_lock:
            self.processed_files = 0
            self.failed_files = 0
            self.processing_files = 0
        
        self.is_processing = True
        self.start_time = time.time()
        
        # 更新界面状态
        self.start_button.config(state=DISABLED)
        self.stop_button.config(state=NORMAL)
        
        # 启动处理线程
        self.processing_thread = threading.Thread(target=self.processing_worker)
        self.processing_thread.daemon = True
        self.processing_thread.start()
        
        # 启动控制台进度监控线程
        self.console_monitor_thread = threading.Thread(target=self.console_progress_monitor)
        self.console_monitor_thread.daemon = True
        self.console_monitor_thread.start()
        
        self.log_message(f"🚀 开始批量处理：SVG 缩放 {self.svg_scale_factor}x，PNG 缩放 {self.png_scale_factor}x", "PRIMARY")
        
        # 控制台启动信息
        print("\n" + "="*60)
        print("🚀 SVG/PNG 批量缩放工具 - 控制台模式")
        print("="*60)
        print(f"📁 目标文件夹: {self.selected_folder}")
        print(f"📄 SVG 文件: {len(self.svg_files)} 个 (缩放倍数: {self.svg_scale_factor})")
        print(f"🖼️ PNG 文件: {len(self.png_files)} 个 (缩放倍数: {self.png_scale_factor})")
        print(f"⚡ 线程数: {self.max_workers}")
        print(f"💾 备份: {'启用' if self.backup_var.get() else '禁用'}")
        print(f"🎨 高质量: {'启用' if self.high_quality_var.get() else '禁用'}")
        print("="*60)
    
    def stop_processing(self):
        """停止处理"""
        self.is_processing = False
        
        # 取消所有未完成的任务
        if self.executor:
            for future in self.futures:
                future.cancel()
            self.executor.shutdown(wait=False)
        
        self.start_button.config(state=NORMAL)
        self.stop_button.config(state=DISABLED)
        self.log_message("⏹️ 用户停止了处理过程", "WARNING")
    
    def processing_worker(self):
        """处理工作线程"""
        try:
            all_files = self.svg_files + self.png_files
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                self.executor = executor
                self.futures = []
                
                # 提交所有任务
                for file_path in all_files:
                    if not self.is_processing:
                        break
                    
                    future = executor.submit(self.process_single_file, file_path)
                    self.futures.append(future)
                
                # 等待所有任务完成
                completed_count = 0
                for future in concurrent.futures.as_completed(self.futures):
                    if not self.is_processing:
                        break
                    
                    try:
                        success, file_path = future.result()
                        completed_count += 1
                        
                        # 更新进度
                        progress = (completed_count / self.total_files) * 100
                        self.log_queue.put(('progress', progress))
                        
                        # 控制台进度条更新
                        self.print_progress_bar(completed_count, self.total_files, 
                                              prefix='🔄 处理进度', suffix='完成')
                        
                    except Exception as e:
                        self.log_message(f"任务执行异常: {str(e)}", "ERROR")
            
            # 处理完成
            if self.is_processing:
                elapsed_time = time.time() - self.start_time
                with self.stats_lock:
                    success_rate = (self.processed_files / self.total_files * 100) if self.total_files > 0 else 0
                    avg_speed = self.processed_files / elapsed_time if elapsed_time > 0 else 0
                    
                    completion_msg = (
                        f"🎉 批量处理完成！成功: {self.processed_files}, 失败: {self.failed_files}, "
                        f"用时: {elapsed_time:.1f}秒"
                    )
                    self.log_message(completion_msg, "SUCCESS")
                    
                    # 控制台完成统计
                    print("\n" + "="*60)
                    print("🎉 批量处理完成！")
                    print("="*60)
                    print(f"✅ 成功处理: {self.processed_files} 个文件")
                    print(f"❌ 处理失败: {self.failed_files} 个文件")
                    print(f"📊 成功率: {success_rate:.1f}%")
                    print(f"⏱️ 总用时: {elapsed_time:.1f} 秒")
                    print(f"⚡ 平均速度: {avg_speed:.1f} 文件/秒")
                    print("="*60)
            
        except Exception as e:
            self.log_message(f"处理过程出现错误: {str(e)}", "ERROR")
        
        finally:
            self.is_processing = False
            self.executor = None
            self.log_queue.put(('finished', None))
    
    def console_progress_monitor(self):
        """控制台进度监控线程"""
        last_processed = 0
        last_time = time.time()
        
        while self.is_processing:
            try:
                time.sleep(2)  # 每2秒更新一次统计
                
                # 检查是否还在处理
                if not self.is_processing:
                    break
                
                current_time = time.time()
                
                # 使用超时锁，避免死锁
                lock_acquired = False
                try:
                    lock_acquired = self.stats_lock.acquire(timeout=1.0)
                    if lock_acquired:
                        current_processed = self.processed_files + self.failed_files
                        
                        # 计算处理速度
                        if current_time > last_time:
                            speed = (current_processed - last_processed) / (current_time - last_time)
                            
                            # 每10秒打印一次详细统计
                            if int(current_time) % 10 == 0:
                                self.print_statistics()
                                if speed > 0:
                                    print(f"⚡ 当前速度: {speed:.1f} 文件/秒")
                        
                        last_processed = current_processed
                        last_time = current_time
                finally:
                    if lock_acquired:
                        self.stats_lock.release()
                
            except Exception as e:
                print(f"进度监控异常: {str(e)}")
                break
    
    def process_single_file(self, file_path):
        """处理单个文件"""
        try:
            # 更新处理中计数
            with self.stats_lock:
                self.processing_files += 1
                self.log_queue.put(('stats', (self.processed_files, self.failed_files, self.processing_files)))
                self.log_queue.put(('current', f"正在处理: {file_path.name}"))
            
            success = False
            
            if file_path.suffix.lower() == '.svg':
                success = self.process_svg_file(file_path)
            elif file_path.suffix.lower() == '.png':
                success = self.process_png_file(file_path)
            
            # 更新统计
            with self.stats_lock:
                self.processing_files -= 1
                if success:
                    self.processed_files += 1
                    self.log_message(f"✅ 处理成功: {file_path.name}", "SUCCESS")
                else:
                    self.failed_files += 1
                    self.log_message(f"❌ 处理失败: {file_path.name}", "ERROR")
                
                self.log_queue.put(('stats', (self.processed_files, self.failed_files, self.processing_files)))
            
            return success, file_path
            
        except Exception as e:
            # 处理异常
            with self.stats_lock:
                self.processing_files -= 1
                self.failed_files += 1
                self.log_queue.put(('stats', (self.processed_files, self.failed_files, self.processing_files)))
            
            self.log_message(f"❌ 处理异常 {file_path.name}: {str(e)}", "ERROR")
            return False, file_path
    
    def process_svg_file(self, svg_path):
        """处理 SVG 文件 - 缩放 pt 数值"""
        try:
            original_path = svg_path
            
            # 备份原文件（如果启用备份）
            if self.backup_var.get():
                backup_path = svg_path.with_suffix('.svg.backup')
                if not backup_path.exists():
                    # 创建备份副本
                    with open(svg_path, 'rb') as src, open(backup_path, 'wb') as dst:
                        dst.write(src.read())
            
            # 读取 SVG 内容
            with open(original_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 使用正则表达式匹配并替换 pt 数值
            pattern = r'(width|height)="(\d+(?:\.\d+)?)pt"'
            
            def replace_pt(match):
                attr_name = match.group(1)
                value = float(match.group(2))
                scaled_value = value * self.svg_scale_factor
                return f'{attr_name}="{scaled_value:.2f}pt"'
            
            new_content = re.sub(pattern, replace_pt, content)
            
            # 检查是否有实际修改
            if new_content == content:
                self.log_message(f"📄 SVG 无需修改: {svg_path.name} (未找到 pt 数值)", "WARNING")
                return True
            
            # 统计修改的数量
            pt_matches = re.findall(pattern, content)
            modified_count = len(pt_matches)
            
            # 直接替换原文件
            with open(original_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            
            # 记录处理信息
            self.log_message(
                f"📄 SVG 处理完成: {svg_path.name} (修改了 {modified_count} 个 pt 数值)", 
                "SUCCESS"
            )
            
            return True
            
        except Exception as e:
            self.log_message(f"❌ SVG 处理异常: {svg_path.name} - {str(e)}", "ERROR")
            return False
    
    def process_png_file(self, png_path):
        """处理 PNG 文件 - 高质量缩放"""
        try:
            if not PIL_AVAILABLE:
                self.log_message(f"❌ PNG 处理失败: {png_path.name} - PIL/Pillow 未安装", "ERROR")
                return False
            
            original_path = png_path
            
            # 备份原文件（如果启用备份）
            if self.backup_var.get():
                backup_path = png_path.with_suffix('.png.backup')
                if not backup_path.exists():
                    # 创建备份副本
                    with open(png_path, 'rb') as src, open(backup_path, 'wb') as dst:
                        dst.write(src.read())
            
            # 打开图片
            with Image.open(original_path) as img:
                # 获取原始尺寸
                original_width, original_height = img.size
                
                # 计算新尺寸
                new_width = int(original_width * self.png_scale_factor)
                new_height = int(original_height * self.png_scale_factor)
                
                # 检查是否需要缩放
                if new_width == original_width and new_height == original_height:
                    self.log_message(f"🖼️ PNG 无需缩放: {png_path.name} (尺寸无变化)", "WARNING")
                    return True
                
                # 高质量缩放
                if self.high_quality_var.get():
                    # 使用 Lanczos 算法进行高质量缩放
                    resized_img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                else:
                    # 使用默认算法
                    resized_img = img.resize((new_width, new_height))
                
                # 直接替换原文件
                # 保持原始质量和透明度
                if img.mode in ('RGBA', 'LA'):
                    resized_img.save(original_path, 'PNG', optimize=False, compress_level=0)
                else:
                    resized_img.save(original_path, 'PNG', optimize=False)
                
                # 记录缩放信息
                self.log_message(
                    f"🖼️ PNG 缩放完成: {png_path.name} "
                    f"({original_width}x{original_height} → {new_width}x{new_height})", 
                    "SUCCESS"
                )
            
            return True
            
        except Exception as e:
            self.log_message(f"❌ PNG 处理异常: {png_path.name} - {str(e)}", "ERROR")
            return False
    
    def log_message(self, message, level="INFO"):
        """添加日志消息到队列（线程安全）"""
        timestamp = time.strftime("%H:%M:%S")
        formatted_message = f"[{timestamp}] {message}"
        
        # 添加到 GUI 日志队列
        self.log_queue.put(('log', formatted_message, level))
        
        # 同时输出到控制台
        self.print_console_message(formatted_message, level)
    
    def update_log(self):
        """更新日志显示"""
        try:
            # 限制每次处理的消息数量，避免无限循环
            max_messages = 50
            message_count = 0
            
            while message_count < max_messages:
                try:
                    msg_type, *args = self.log_queue.get_nowait()
                    message_count += 1
                    
                    if msg_type == 'log':
                        message, level = args
                        self.log_text.insert(END, message + '\n', level)
                        self.log_text.see(END)
                    
                    elif msg_type == 'progress':
                        progress = args[0]
                        self.progress_var.set(progress)
                    
                    elif msg_type == 'stats':
                        success, failed, processing = args[0]
                        self.success_label.config(text=f"已处理: {success}")
                        self.failed_label.config(text=f"失败: {failed}")
                        self.processing_label.config(text=f"处理中: {processing}")
                        self.total_label.config(text=f"总计: {self.total_files}")
                    
                    elif msg_type == 'current':
                        current_file = args[0]
                        self.current_label.config(text=current_file)
                    
                    elif msg_type == 'finished':
                        self.start_button.config(state=NORMAL)
                        self.stop_button.config(state=DISABLED)
                        self.current_label.config(text="处理完成")
                        
                except queue.Empty:
                    break
                    
        except Exception as e:
            print(f"日志更新异常: {str(e)}")
        
        # 继续更新，但确保不会无限递归
        if hasattr(self, 'root') and self.root.winfo_exists():
            self.root.after(100, self.update_log)
    
    def print_console_message(self, message, level="INFO"):
        """输出彩色控制台消息"""
        # ANSI 颜色代码
        colors = {
            'INFO': '\033[37m',      # 白色
            'SUCCESS': '\033[92m',   # 绿色
            'ERROR': '\033[91m',     # 红色
            'WARNING': '\033[93m',   # 黄色
            'PRIMARY': '\033[94m',   # 蓝色
            'RESET': '\033[0m'       # 重置
        }
        
        color = colors.get(level, colors['INFO'])
        reset = colors['RESET']
        
        # 输出彩色消息
        print(f"{color}{message}{reset}")
        
        # 刷新输出缓冲区，确保实时显示
        sys.stdout.flush()
    
    def print_progress_bar(self, current, total, prefix='进度', suffix='完成', length=50):
        """打印进度条到控制台"""
        percent = (current / total) * 100
        filled_length = int(length * current // total)
        bar = '█' * filled_length + '-' * (length - filled_length)
        
        # 使用 \r 回到行首，实现进度条动态更新
        print(f'\r{prefix} |{bar}| {current}/{total} ({percent:.1f}%) {suffix}', end='', flush=True)
        
        # 如果完成，换行
        if current == total:
            print()
    
    def print_statistics(self):
        """打印统计信息到控制台"""
        try:
            # 使用超时锁，避免死锁
            if self.stats_lock.acquire(timeout=0.5):
                try:
                    total = self.total_files
                    processed = self.processed_files
                    failed = self.failed_files
                    processing = self.processing_files
                    
                    print(f"\n📊 实时统计:")
                    print(f"   总计: {total} 个文件")
                    print(f"   ✅ 已处理: {processed} 个")
                    print(f"   ❌ 失败: {failed} 个") 
                    print(f"   ⏳ 处理中: {processing} 个")
                    
                    if total > 0:
                        progress_percent = ((processed + failed) / total) * 100
                        print(f"   📈 整体进度: {progress_percent:.1f}%")
                    print("-" * 50)
                finally:
                    self.stats_lock.release()
        except Exception as e:
            print(f"统计信息显示异常: {str(e)}")
    
    def clear_log(self):
        """清空日志"""
        self.log_text.delete(1.0, END)

def main():
    """主函数"""
    # 控制台欢迎信息
    print("="*70)
    print("🎨 SVG/PNG 批量缩放工具 - Apple 设计风格")
    print("="*70)
    print("📄 SVG 功能: 自动缩放 width/height 的 pt 数值")
    print("🖼️ PNG 功能: 高质量缩放，保持清晰度")
    print("📁 支持递归扫描所有子文件夹")
    print("⚡ 8 线程并发处理，快速完成")
    print("💾 自动备份原文件，安全可靠")
    print("="*70)
    print("💡 提示: 控制台将显示详细的处理进度和统计信息")
    print("="*70)
    
    root = Tk()
    app = SVGPNGScaler(root)
    
    # 居中显示窗口
    root.update_idletasks()
    x = (root.winfo_screenwidth() // 2) - (root.winfo_width() // 2)
    y = (root.winfo_screenheight() // 2) - (root.winfo_height() // 2)
    root.geometry(f"+{x}+{y}")
    
    root.mainloop()

if __name__ == "__main__":
    main() 