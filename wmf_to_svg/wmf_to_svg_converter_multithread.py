#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WMF 转矢量 SVG 批量转换器 - 多线程并发版本
使用 ImageMagick + Potrace 实现真正的矢量化转换
支持 20 线程并发处理，大幅提升转换速度
"""

import os
import sys
import subprocess
import threading
import time
import concurrent.futures
from pathlib import Path
from tkinter import *
from tkinter import ttk, filedialog, messagebox
from tkinter.scrolledtext import ScrolledText
import queue
from threading import Lock

class WMFToSVGConverter:
    def __init__(self, root):
        self.root = root
        self.root.title("WMF 转矢量 SVG 批量转换器 - 多线程版")
        self.root.geometry("900x700")
        self.root.configure(bg='#f0f0f0')
        
        # 设置图标和样式
        self.setup_styles()
        
        # 工具路径配置
        self.imagemagick_path = ""
        self.potrace_path = ""
        self.selected_folder = ""
        
        # 转换统计 - 使用锁保护
        self.stats_lock = Lock()
        self.total_files = 0
        self.converted_files = 0
        self.failed_files = 0
        self.processing_files = 0
        
        # 多线程配置
        self.max_workers = 20  # 最大并发线程数
        self.executor = None
        self.futures = []
        
        # 线程控制
        self.is_converting = False
        self.log_queue = queue.Queue()
        
        # 创建界面
        self.create_widgets()
        
        # 启动日志更新线程
        self.update_log()
        
        # 自动检测工具
        self.auto_detect_tools()
    
    def setup_styles(self):
        """设置界面样式"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # 配置样式
        style.configure('Title.TLabel', font=('Microsoft YaHei UI', 16, 'bold'), 
                       background='#f0f0f0', foreground='#2c3e50')
        style.configure('Heading.TLabel', font=('Microsoft YaHei UI', 10, 'bold'), 
                       background='#f0f0f0', foreground='#34495e')
        style.configure('Info.TLabel', font=('Microsoft YaHei UI', 9), 
                       background='#f0f0f0', foreground='#7f8c8d')
        style.configure('Success.TLabel', font=('Microsoft YaHei UI', 9), 
                       background='#f0f0f0', foreground='#27ae60')
        style.configure('Error.TLabel', font=('Microsoft YaHei UI', 9), 
                       background='#f0f0f0', foreground='#e74c3c')
        style.configure('Warning.TLabel', font=('Microsoft YaHei UI', 9), 
                       background='#f0f0f0', foreground='#f39c12')
    
    def create_widgets(self):
        """创建界面组件"""
        # 主标题
        title_frame = Frame(self.root, bg='#f0f0f0', pady=10)
        title_frame.pack(fill=X)
        
        title_label = ttk.Label(title_frame, text="🚀 WMF 转矢量 SVG 批量转换器 - 多线程版", 
                               style='Title.TLabel')
        title_label.pack()
        
        subtitle_label = ttk.Label(title_frame, 
                                  text="基于 ImageMagick + Potrace，支持 20 线程并发处理", 
                                  style='Info.TLabel')
        subtitle_label.pack()
        
        # 工具配置区域
        self.create_tool_config_section()
        
        # 文件夹选择区域
        self.create_folder_selection_section()
        
        # 转换参数区域
        self.create_parameters_section()
        
        # 多线程配置区域
        self.create_threading_section()
        
        # 控制按钮区域
        self.create_control_section()
        
        # 进度显示区域
        self.create_progress_section()
        
        # 日志输出区域
        self.create_log_section()
    
    def create_tool_config_section(self):
        """创建工具配置区域"""
        tool_frame = ttk.LabelFrame(self.root, text="🔧 工具配置", padding=10)
        tool_frame.pack(fill=X, padx=10, pady=5)
        
        # ImageMagick 路径
        ttk.Label(tool_frame, text="ImageMagick 路径:", style='Heading.TLabel').grid(
            row=0, column=0, sticky=W, pady=2)
        
        self.imagemagick_var = StringVar()
        imagemagick_entry = ttk.Entry(tool_frame, textvariable=self.imagemagick_var, 
                                     width=60, state='readonly')
        imagemagick_entry.grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Button(tool_frame, text="浏览", 
                  command=self.browse_imagemagick).grid(row=0, column=2, padx=5)
        
        # Potrace 路径
        ttk.Label(tool_frame, text="Potrace 路径:", style='Heading.TLabel').grid(
            row=1, column=0, sticky=W, pady=2)
        
        self.potrace_var = StringVar()
        potrace_entry = ttk.Entry(tool_frame, textvariable=self.potrace_var, 
                                 width=60, state='readonly')
        potrace_entry.grid(row=1, column=1, padx=5, pady=2)
        
        ttk.Button(tool_frame, text="浏览", 
                  command=self.browse_potrace).grid(row=1, column=2, padx=5)
        
        # 工具状态指示
        self.tool_status_label = ttk.Label(tool_frame, text="⚠️ 请配置工具路径", 
                                          style='Error.TLabel')
        self.tool_status_label.grid(row=2, column=0, columnspan=3, pady=5)
    
    def create_folder_selection_section(self):
        """创建文件夹选择区域"""
        folder_frame = ttk.LabelFrame(self.root, text="📁 文件夹选择", padding=10)
        folder_frame.pack(fill=X, padx=10, pady=5)
        
        ttk.Label(folder_frame, text="目标文件夹:", style='Heading.TLabel').grid(
            row=0, column=0, sticky=W, pady=2)
        
        self.folder_var = StringVar()
        folder_entry = ttk.Entry(folder_frame, textvariable=self.folder_var, 
                                width=60, state='readonly')
        folder_entry.grid(row=0, column=1, padx=5, pady=2)
        
        ttk.Button(folder_frame, text="选择文件夹", 
                  command=self.browse_folder).grid(row=0, column=2, padx=5)
        
        # 文件统计
        self.file_stats_label = ttk.Label(folder_frame, text="未选择文件夹", 
                                         style='Info.TLabel')
        self.file_stats_label.grid(row=1, column=0, columnspan=3, pady=5)
    
    def create_parameters_section(self):
        """创建转换参数区域"""
        params_frame = ttk.LabelFrame(self.root, text="⚙️ 转换参数", padding=10)
        params_frame.pack(fill=X, padx=10, pady=5)
        
        # 分辨率设置
        ttk.Label(params_frame, text="渲染分辨率 (DPI):", style='Heading.TLabel').grid(
            row=0, column=0, sticky=W, pady=2)
        
        self.density_var = StringVar(value="600")
        density_spinbox = ttk.Spinbox(params_frame, from_=300, to=1200, 
                                     textvariable=self.density_var, width=10)
        density_spinbox.grid(row=0, column=1, sticky=W, padx=5)
        
        # 阈值设置
        ttk.Label(params_frame, text="二值化阈值 (%):", style='Heading.TLabel').grid(
            row=0, column=2, sticky=W, padx=(20,5), pady=2)
        
        self.threshold_var = StringVar(value="60")
        threshold_spinbox = ttk.Spinbox(params_frame, from_=10, to=90, 
                                       textvariable=self.threshold_var, width=10)
        threshold_spinbox.grid(row=0, column=3, sticky=W, padx=5)
        
        # 平滑度设置
        ttk.Label(params_frame, text="平滑度:", style='Heading.TLabel').grid(
            row=1, column=0, sticky=W, pady=2)
        
        self.smooth_var = StringVar(value="0.2")
        smooth_spinbox = ttk.Spinbox(params_frame, from_=0.1, to=1.0, increment=0.1,
                                    textvariable=self.smooth_var, width=10)
        smooth_spinbox.grid(row=1, column=1, sticky=W, padx=5)
        
        # 保留原文件选项
        self.keep_original_var = BooleanVar(value=True)
        keep_check = ttk.Checkbutton(params_frame, text="保留原始 WMF 文件", 
                                    variable=self.keep_original_var)
        keep_check.grid(row=1, column=2, columnspan=2, sticky=W, padx=(20,5))
    
    def create_threading_section(self):
        """创建多线程配置区域"""
        thread_frame = ttk.LabelFrame(self.root, text="🔥 多线程配置", padding=10)
        thread_frame.pack(fill=X, padx=10, pady=5)
        
        # 线程数设置
        ttk.Label(thread_frame, text="并发线程数:", style='Heading.TLabel').grid(
            row=0, column=0, sticky=W, pady=2)
        
        self.thread_count_var = StringVar(value="20")
        thread_spinbox = ttk.Spinbox(thread_frame, from_=1, to=50, 
                                    textvariable=self.thread_count_var, width=10)
        thread_spinbox.grid(row=0, column=1, sticky=W, padx=5)
        
        ttk.Label(thread_frame, text="(建议: 4-20，过多可能影响系统性能)", 
                 style='Info.TLabel').grid(row=0, column=2, sticky=W, padx=10)
        
        # 性能提示
        perf_label = ttk.Label(thread_frame, 
                              text="💡 多线程可显著提升批量转换速度，但会增加 CPU 和内存使用", 
                              style='Warning.TLabel')
        perf_label.grid(row=1, column=0, columnspan=3, pady=5)
    
    def create_control_section(self):
        """创建控制按钮区域"""
        control_frame = Frame(self.root, bg='#f0f0f0', pady=10)
        control_frame.pack(fill=X)
        
        self.start_button = ttk.Button(control_frame, text="🚀 开始并发转换", 
                                      command=self.start_conversion, 
                                      style='Accent.TButton')
        self.start_button.pack(side=LEFT, padx=10)
        
        self.stop_button = ttk.Button(control_frame, text="⏹️ 停止转换", 
                                     command=self.stop_conversion, 
                                     state=DISABLED)
        self.stop_button.pack(side=LEFT, padx=5)
        
        self.clear_button = ttk.Button(control_frame, text="🗑️ 清空日志", 
                                      command=self.clear_log)
        self.clear_button.pack(side=RIGHT, padx=10)
    
    def create_progress_section(self):
        """创建进度显示区域"""
        progress_frame = ttk.LabelFrame(self.root, text="📊 转换进度", padding=10)
        progress_frame.pack(fill=X, padx=10, pady=5)
        
        # 进度条
        self.progress_var = DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, 
                                           maximum=100, length=500)
        self.progress_bar.pack(fill=X, pady=5)
        
        # 统计信息
        stats_frame = Frame(progress_frame, bg='#f0f0f0')
        stats_frame.pack(fill=X)
        
        self.total_label = ttk.Label(stats_frame, text="总计: 0", style='Info.TLabel')
        self.total_label.pack(side=LEFT)
        
        self.success_label = ttk.Label(stats_frame, text="成功: 0", style='Success.TLabel')
        self.success_label.pack(side=LEFT, padx=15)
        
        self.failed_label = ttk.Label(stats_frame, text="失败: 0", style='Error.TLabel')
        self.failed_label.pack(side=LEFT, padx=15)
        
        self.processing_label = ttk.Label(stats_frame, text="处理中: 0", style='Warning.TLabel')
        self.processing_label.pack(side=LEFT, padx=15)
        
        self.current_label = ttk.Label(stats_frame, text="", style='Info.TLabel')
        self.current_label.pack(side=RIGHT)
    
    def create_log_section(self):
        """创建日志输出区域"""
        log_frame = ttk.LabelFrame(self.root, text="📝 转换日志", padding=5)
        log_frame.pack(fill=BOTH, expand=True, padx=10, pady=5)
        
        self.log_text = ScrolledText(log_frame, height=10, font=('Consolas', 9))
        self.log_text.pack(fill=BOTH, expand=True)
        
        # 配置日志颜色
        self.log_text.tag_config('INFO', foreground='#2c3e50')
        self.log_text.tag_config('SUCCESS', foreground='#27ae60')
        self.log_text.tag_config('ERROR', foreground='#e74c3c')
        self.log_text.tag_config('WARNING', foreground='#f39c12')
        self.log_text.tag_config('THREAD', foreground='#8e44ad')
    
    def auto_detect_tools(self):
        """自动检测工具路径"""
        # 检测当前目录下的工具
        current_dir = Path.cwd()
        
        # 检测 ImageMagick
        imagemagick_paths = [
            current_dir / "tools" / "imagemagick" / "ImageMagick-7.1.2-1-portable-Q16-x64" / "magick.exe",
            current_dir / "tools" / "ImageMagick-7.1.2-1-portable-Q16-x64" / "magick.exe"
        ]
        
        for path in imagemagick_paths:
            if path.exists():
                self.imagemagick_path = str(path)
                self.imagemagick_var.set(str(path))
                break
        
        # 检测 Potrace
        potrace_paths = [
            current_dir / "tools" / "potrace-1.16.win64" / "potrace.exe",
            current_dir / "tools" / "potrace" / "potrace.exe"
        ]
        
        for path in potrace_paths:
            if path.exists():
                self.potrace_path = str(path)
                self.potrace_var.set(str(path))
                break
        
        self.update_tool_status()
    
    def browse_imagemagick(self):
        """浏览 ImageMagick 路径"""
        filename = filedialog.askopenfilename(
            title="选择 ImageMagick magick.exe",
            filetypes=[("可执行文件", "*.exe"), ("所有文件", "*.*")]
        )
        if filename:
            self.imagemagick_path = filename
            self.imagemagick_var.set(filename)
            self.update_tool_status()
    
    def browse_potrace(self):
        """浏览 Potrace 路径"""
        filename = filedialog.askopenfilename(
            title="选择 Potrace potrace.exe",
            filetypes=[("可执行文件", "*.exe"), ("所有文件", "*.*")]
        )
        if filename:
            self.potrace_path = filename
            self.potrace_var.set(filename)
            self.update_tool_status()
    
    def update_tool_status(self):
        """更新工具状态"""
        if self.imagemagick_path and self.potrace_path:
            if os.path.exists(self.imagemagick_path) and os.path.exists(self.potrace_path):
                self.tool_status_label.config(text="✅ 工具配置完成", style='Success.TLabel')
                return True
        
        self.tool_status_label.config(text="⚠️ 请配置正确的工具路径", style='Error.TLabel')
        return False
    
    def browse_folder(self):
        """选择目标文件夹"""
        folder = filedialog.askdirectory(title="选择包含 WMF 文件的文件夹")
        if folder:
            self.selected_folder = folder
            self.folder_var.set(folder)
            self.scan_wmf_files()
    
    def scan_wmf_files(self):
        """扫描 WMF 文件"""
        if not self.selected_folder:
            return
        
        wmf_files = []
        folder_path = Path(self.selected_folder)
        
        # 递归扫描 WMF 文件
        for wmf_file in folder_path.rglob("*.wmf"):
            wmf_files.append(wmf_file)
        
        self.wmf_files = wmf_files
        self.total_files = len(wmf_files)
        
        if self.total_files > 0:
            self.file_stats_label.config(
                text=f"找到 {self.total_files} 个 WMF 文件", 
                style='Success.TLabel'
            )
            self.log_message(f"扫描完成：在 {self.selected_folder} 中找到 {self.total_files} 个 WMF 文件")
        else:
            self.file_stats_label.config(
                text="未找到 WMF 文件", 
                style='Error.TLabel'
            )
            self.log_message("未在选择的文件夹中找到 WMF 文件", "WARNING")
    
    def start_conversion(self):
        """开始并发转换"""
        if not self.update_tool_status():
            messagebox.showerror("错误", "请先配置正确的工具路径！")
            return
        
        if not self.selected_folder or self.total_files == 0:
            messagebox.showerror("错误", "请先选择包含 WMF 文件的文件夹！")
            return
        
        # 获取线程数配置
        try:
            self.max_workers = int(self.thread_count_var.get())
            if self.max_workers < 1 or self.max_workers > 50:
                raise ValueError("线程数超出范围")
        except ValueError:
            messagebox.showerror("错误", "请输入有效的线程数 (1-50)！")
            return
        
        # 重置统计
        with self.stats_lock:
            self.converted_files = 0
            self.failed_files = 0
            self.processing_files = 0
        
        self.is_converting = True
        
        # 更新界面状态
        self.start_button.config(state=DISABLED)
        self.stop_button.config(state=NORMAL)
        
        # 启动并发转换线程
        self.conversion_thread = threading.Thread(target=self.concurrent_conversion_worker)
        self.conversion_thread.daemon = True
        self.conversion_thread.start()
    
    def stop_conversion(self):
        """停止转换"""
        self.is_converting = False
        
        # 取消所有未完成的任务
        if self.executor:
            for future in self.futures:
                future.cancel()
            self.executor.shutdown(wait=False)
        
        self.start_button.config(state=NORMAL)
        self.stop_button.config(state=DISABLED)
        self.log_message("用户停止了转换过程", "WARNING")
    
    def concurrent_conversion_worker(self):
        """并发转换工作线程"""
        try:
            self.log_message(f"🚀 开始并发转换，使用 {self.max_workers} 个线程...", "INFO")
            
            # 创建线程池
            with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                self.executor = executor
                
                # 提交所有转换任务
                self.futures = []
                for i, wmf_file in enumerate(self.wmf_files):
                    if not self.is_converting:
                        break
                    
                    future = executor.submit(self.convert_single_file_threaded, wmf_file, i)
                    self.futures.append(future)
                
                # 等待所有任务完成
                completed_count = 0
                for future in concurrent.futures.as_completed(self.futures):
                    if not self.is_converting:
                        break
                    
                    try:
                        success, wmf_file, thread_id = future.result()
                        completed_count += 1
                        
                        # 更新进度
                        progress = (completed_count / self.total_files) * 100
                        self.log_queue.put(('progress', progress))
                        
                    except Exception as e:
                        self.log_message(f"任务执行异常: {str(e)}", "ERROR")
            
            # 转换完成
            if self.is_converting:
                with self.stats_lock:
                    self.log_message(
                        f"🎉 并发转换完成！成功: {self.converted_files}, 失败: {self.failed_files}", 
                        "SUCCESS"
                    )
            
        except Exception as e:
            self.log_message(f"并发转换过程出现错误: {str(e)}", "ERROR")
        
        finally:
            self.is_converting = False
            self.executor = None
            self.log_queue.put(('finished', None))
    
    def convert_single_file_threaded(self, wmf_file, file_index):
        """线程安全的单文件转换"""
        thread_id = threading.current_thread().ident
        
        try:
            # 更新处理中计数
            with self.stats_lock:
                self.processing_files += 1
                self.log_queue.put(('stats', (self.converted_files, self.failed_files, self.processing_files)))
            
            # 获取相对路径用于显示
            relative_path = wmf_file.relative_to(Path(self.selected_folder))
            
            # 记录开始处理
            self.log_message(f"[线程-{thread_id % 10000}] 开始处理: {relative_path}", "THREAD")
            
            # 执行转换
            success = self.convert_single_file(wmf_file)
            
            # 更新统计
            with self.stats_lock:
                self.processing_files -= 1
                if success:
                    self.converted_files += 1
                    self.log_message(f"[线程-{thread_id % 10000}] ✅ 转换成功: {relative_path}", "SUCCESS")
                else:
                    self.failed_files += 1
                    self.log_message(f"[线程-{thread_id % 10000}] ❌ 转换失败: {relative_path}", "ERROR")
                
                # 更新界面统计
                self.log_queue.put(('stats', (self.converted_files, self.failed_files, self.processing_files)))
            
            return success, wmf_file, thread_id
            
        except Exception as e:
            # 处理异常
            with self.stats_lock:
                self.processing_files -= 1
                self.failed_files += 1
                self.log_queue.put(('stats', (self.converted_files, self.failed_files, self.processing_files)))
            
            self.log_message(f"[线程-{thread_id % 10000}] 异常: {wmf_file.name} - {str(e)}", "ERROR")
            return False, wmf_file, thread_id
    
    def convert_single_file(self, wmf_file):
        """转换单个文件（线程安全）"""
        try:
            # 生成临时 PBM 文件路径（使用线程ID避免冲突）
            thread_id = threading.current_thread().ident
            temp_pbm = wmf_file.with_suffix(f'.temp_{thread_id}.pbm')
            
            # 生成输出 SVG 文件路径
            output_svg = wmf_file.with_suffix('.svg')
            
            # 第一步：使用 ImageMagick 转换为 PBM
            imagemagick_cmd = [
                self.imagemagick_path,
                '-density', self.density_var.get(),
                str(wmf_file),
                '-background', 'white',
                '-alpha', 'off',
                '-colorspace', 'gray',
                '-threshold', f"{self.threshold_var.get()}%",
                '-type', 'bilevel',
                str(temp_pbm)
            ]
            
            result1 = subprocess.run(imagemagick_cmd, capture_output=True, text=True, 
                                   timeout=30)  # 添加超时防止卡死
            if result1.returncode != 0:
                self.log_message(f"ImageMagick 错误 ({wmf_file.name}): {result1.stderr}", "ERROR")
                return False
            
            # 第二步：使用 Potrace 转换为 SVG
            potrace_cmd = [
                self.potrace_path,
                '-s',
                '--opttolerance', self.smooth_var.get(),
                '-o', str(output_svg),
                str(temp_pbm)
            ]
            
            result2 = subprocess.run(potrace_cmd, capture_output=True, text=True,
                                   timeout=30)  # 添加超时防止卡死
            if result2.returncode != 0:
                self.log_message(f"Potrace 错误 ({wmf_file.name}): {result2.stderr}", "ERROR")
                return False
            
            # 清理临时文件
            if temp_pbm.exists():
                temp_pbm.unlink()
            
            return True
            
        except subprocess.TimeoutExpired:
            self.log_message(f"转换超时: {wmf_file.name}", "ERROR")
            return False
        except Exception as e:
            self.log_message(f"转换文件 {wmf_file.name} 时出错: {str(e)}", "ERROR")
            return False
    
    def log_message(self, message, level="INFO"):
        """添加日志消息到队列（线程安全）"""
        timestamp = time.strftime("%H:%M:%S")
        self.log_queue.put(('log', f"[{timestamp}] {message}", level))
    
    def update_log(self):
        """更新日志显示"""
        try:
            while True:
                msg_type, *args = self.log_queue.get_nowait()
                
                if msg_type == 'log':
                    message, level = args
                    self.log_text.insert(END, message + '\n', level)
                    self.log_text.see(END)
                
                elif msg_type == 'progress':
                    progress = args[0]
                    self.progress_var.set(progress)
                
                elif msg_type == 'stats':
                    success, failed, processing = args[0]
                    self.success_label.config(text=f"成功: {success}")
                    self.failed_label.config(text=f"失败: {failed}")
                    self.processing_label.config(text=f"处理中: {processing}")
                    self.total_label.config(text=f"总计: {self.total_files}")
                
                elif msg_type == 'current':
                    current_file = args[0]
                    self.current_label.config(text=current_file)
                
                elif msg_type == 'finished':
                    self.start_button.config(state=NORMAL)
                    self.stop_button.config(state=DISABLED)
                    self.current_label.config(text="转换完成")
                
        except queue.Empty:
            pass
        
        # 继续更新
        self.root.after(100, self.update_log)
    
    def clear_log(self):
        """清空日志"""
        self.log_text.delete(1.0, END)

def main():
    """主函数"""
    root = Tk()
    app = WMFToSVGConverter(root)
    
    # 设置窗口图标（如果有的话）
    try:
        root.iconbitmap('icon.ico')
    except:
        pass
    
    # 居中显示窗口
    root.update_idletasks()
    x = (root.winfo_screenwidth() // 2) - (root.winfo_width() // 2)
    y = (root.winfo_screenheight() // 2) - (root.winfo_height() // 2)
    root.geometry(f"+{x}+{y}")
    
    root.mainloop()

if __name__ == "__main__":
    main() 