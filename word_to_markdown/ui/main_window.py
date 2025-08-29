#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import sys
import json
import time
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
    QPushButton, QLabel, QFileDialog, QProgressBar,
    QListWidget, QListWidgetItem, QMessageBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize
from PyQt6.QtGui import QIcon, QFont

from converters.converter_manager import ConverterManager
from ui.custom_widgets import RoundedButton, StatusLabel, FileListWidget
from ui.icons import get_folder_icon, get_start_icon, get_stop_icon

# 断点续转：状态文件
STATUS_JSON_NAME = "_conversion_status.json"

def _status_json_path(folder_path: str) -> str:
    return os.path.join(folder_path, STATUS_JSON_NAME)

def _load_status_map(folder_path: str) -> dict:
    path = _status_json_path(folder_path)
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {}

def _save_status_map(folder_path: str, status_map: dict) -> None:
    try:
        with open(_status_json_path(folder_path), 'w', encoding='utf-8') as f:
            json.dump(status_map, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

class ConversionThread(QThread):
    """
    转换线程，用于在后台执行文档转换
    """
    progress_signal = pyqtSignal(int, int)  # 当前进度, 总任务数
    file_done_signal = pyqtSignal(str, bool, str)  # 文件路径, 是否成功, 错误信息
    finished_signal = pyqtSignal(int, int)  # 成功数, 失败数

    def __init__(self, folder_path):
        super().__init__()
        self.folder_path = folder_path
        self.is_running = True

    def run(self):
        """执行转换任务"""
        # 基于JSON状态加载待转换文件列表
        file_list = self._get_document_files(self.folder_path)
        total = len(file_list)
        success_count = 0
        fail_count = 0
        # 载入状态映射（相对路径 -> 0/1）
        status_map = _load_status_map(self.folder_path)

        print(f"开始批量转换，共 {total} 个文件")
        
        with ConverterManager() as converter_manager:
            for i, file_path in enumerate(file_list):
                if not self.is_running:
                    print("用户停止转换")
                    break

                print(f"\n=== 处理文件 {i+1}/{total}: {os.path.basename(file_path)} ===")
                file_start_time = time.time()
                
                try:
                    output_path = self._get_output_path(file_path)
                    
                    # 设置单文件超时时间（根据文件大小动态调整）
                    try:
                        file_size = os.path.getsize(file_path)
                        # 基础超时10分钟，大文件额外增加时间
                        timeout = 600 + min(300, file_size // (1024 * 1024))  # 每MB增加1秒，最多额外5分钟
                    except:
                        timeout = 600  # 默认10分钟
                    
                    print(f"文件大小: {file_size/1024/1024:.1f}MB, 超时设置: {timeout}s")
                    
                    success = converter_manager.convert_file(file_path, output_path, per_file_timeout_seconds=timeout)
                    
                    if success:
                        success_count += 1
                        # 成功后更新状态为1
                        rel_path = os.path.relpath(file_path, self.folder_path)
                        status_map[rel_path] = 1
                        _save_status_map(self.folder_path, status_map)
                        elapsed = time.time() - file_start_time
                        print(f"✓ 转换成功，耗时 {elapsed:.1f}s")
                        self.file_done_signal.emit(file_path, True, "")
                    else:
                        fail_count += 1
                        elapsed = time.time() - file_start_time
                        print(f"✗ 转换失败，耗时 {elapsed:.1f}s")
                        self.file_done_signal.emit(file_path, False, "转换失败")
                
                except Exception as e:
                    fail_count += 1
                    elapsed = time.time() - file_start_time
                    error_msg = str(e)
                    print(f"✗ 转换异常: {error_msg}，耗时 {elapsed:.1f}s")
                    
                    # 记录详细错误信息
                    error_log_path = os.path.join(self.folder_path, "_conversion_errors.log")
                    try:
                        with open(error_log_path, "a", encoding="utf-8") as f:
                            import datetime
                            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            f.write(f"[{timestamp}] {os.path.basename(file_path)}: {error_msg}\n")
                    except:
                        pass
                    
                    self.file_done_signal.emit(file_path, False, str(e))
                
                self.progress_signal.emit(i + 1, total)
                
                # 每处理10个文件保存一次状态
                if (i + 1) % 10 == 0:
                    _save_status_map(self.folder_path, status_map)
                    print(f"已处理 {i+1}/{total} 个文件，成功 {success_count}，失败 {fail_count}")
         
        # 最终保存状态
        _save_status_map(self.folder_path, status_map)
        print(f"\n=== 批量转换完成 ===")
        print(f"总计: {total} 个文件")
        print(f"成功: {success_count} 个")
        print(f"失败: {fail_count} 个")
        
        self.finished_signal.emit(success_count, fail_count)

    def stop(self):
        """停止转换任务"""
        self.is_running = False
    
    def _get_document_files(self, folder_path):
        """获取所有Word和PDF文件（仅包含“解析版”），并根据JSON状态筛选未转换(0)的文件"""
        status_map = _load_status_map(folder_path)
        file_list = []
        for root, _, files in os.walk(folder_path):
            for file in files:
                if file.lower().endswith(('.docx', '.doc', '.pdf')) and ('解析版' in file):
                    full_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_path, folder_path)
                    # 初始化状态为0（未完成）
                    if rel_path not in status_map:
                        status_map[rel_path] = 0
                    # 仅添加未完成条目
                    if status_map.get(rel_path, 0) == 0:
                        file_list.append(full_path)
        # 扫描后同步回写状态文件
        _save_status_map(folder_path, status_map)
        return file_list
    
    def _get_output_path(self, input_path):
        """获取输出文件路径"""
        base_path = os.path.splitext(input_path)[0]
        return f"{base_path}.md"


class MainWindow(QMainWindow):
    """
    主窗口类
    """
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.conversion_thread = None
    
    def init_ui(self):
        """初始化UI"""
        self.setWindowTitle("Office文档转Markdown工具")
        self.setMinimumSize(800, 600)
        
        # 创建中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # 主布局
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        # 标题
        title_label = QLabel("Office文档转Markdown工具")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        main_layout.addWidget(title_label)
        
        # 文件夹选择区域
        folder_layout = QHBoxLayout()
        self.folder_path_label = QLabel("请选择文件夹...")
        self.folder_path_label.setStyleSheet("padding: 10px; border-radius: 10px; background-color: #f0f0f0;")
        
        self.select_folder_btn = RoundedButton("选择文件夹")
        self.select_folder_btn.setIcon(get_folder_icon())
        self.select_folder_btn.clicked.connect(self.select_folder)
        
        folder_layout.addWidget(self.folder_path_label, 7)
        folder_layout.addWidget(self.select_folder_btn, 3)
        main_layout.addLayout(folder_layout)
        
        # 文件列表
        self.file_list = FileListWidget()
        main_layout.addWidget(self.file_list, 1)
        
        # 进度条
        progress_layout = QVBoxLayout()
        progress_label = QLabel("转换进度:")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border-radius: 10px;
                background-color: #f0f0f0;
                text-align: center;
                height: 25px;
            }
            QProgressBar::chunk {
                background-color: #a6c7ff;
                border-radius: 10px;
            }
        """)
        
        progress_layout.addWidget(progress_label)
        progress_layout.addWidget(self.progress_bar)
        main_layout.addLayout(progress_layout)
        
        # 状态信息
        self.status_label = StatusLabel("准备就绪")
        main_layout.addWidget(self.status_label)
        
        # 操作按钮
        button_layout = QHBoxLayout()
        
        self.start_btn = RoundedButton("开始转换")
        self.start_btn.setIcon(get_start_icon())
        self.start_btn.clicked.connect(self.start_conversion)
        
        self.stop_btn = RoundedButton("停止转换")
        self.stop_btn.setIcon(get_stop_icon())
        self.stop_btn.clicked.connect(self.stop_conversion)
        self.stop_btn.setEnabled(False)
        
        button_layout.addStretch()
        button_layout.addWidget(self.start_btn)
        button_layout.addWidget(self.stop_btn)
        button_layout.addStretch()
        
        main_layout.addLayout(button_layout)
    
    def select_folder(self):
        """选择文件夹"""
        folder_path = QFileDialog.getExistingDirectory(self, "选择文件夹")
        if folder_path:
            self.folder_path_label.setText(folder_path)
            self.scan_files(folder_path)
    
    def scan_files(self, folder_path):
        """扫描文件夹中的文档文件（断点续转：使用JSON，仅显示未转换的）"""
        self.file_list.clear()
        status_map = _load_status_map(folder_path)
        pending = 0
        added = 0
        for root, _, files in os.walk(folder_path):
            for file in files:
                if file.lower().endswith(('.docx', '.doc', '.pdf')) and ('解析版' in file):
                    file_path = os.path.join(root, file)
                    rel_path = os.path.relpath(file_path, folder_path)
                    if rel_path not in status_map:
                        status_map[rel_path] = 0
                    if status_map.get(rel_path, 0) == 0:
                        self.file_list.add_file(rel_path, "待转换")
                        added += 1
                        pending += 1
        _save_status_map(folder_path, status_map)
        self.status_label.set_info(f"找到 {pending} 个待转换文档（使用JSON断点续转，文件名包含‘解析版’）")
    
    def start_conversion(self):
        """开始转换"""
        folder_path = self.folder_path_label.text()
        if folder_path == "请选择文件夹...":
            QMessageBox.warning(self, "警告", "请先选择一个文件夹！")
            return
        
        # 更新UI状态
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.select_folder_btn.setEnabled(False)
        self.status_label.set_info("正在转换...")
        self.progress_bar.setValue(0)
        
        # 重置文件列表状态
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            self.file_list.update_status(item, "待转换")
        
        # 创建并启动转换线程
        self.conversion_thread = ConversionThread(folder_path)
        self.conversion_thread.progress_signal.connect(self.update_progress)
        self.conversion_thread.file_done_signal.connect(self.update_file_status)
        self.conversion_thread.finished_signal.connect(self.conversion_finished)
        self.conversion_thread.start()
    
    def stop_conversion(self):
        """停止转换"""
        if self.conversion_thread and self.conversion_thread.isRunning():
            self.conversion_thread.stop()
            self.status_label.set_warning("用户已停止转换")
            self.stop_btn.setEnabled(False)
    
    def update_progress(self, current, total):
        """更新进度条"""
        percentage = int(current / total * 100) if total > 0 else 0
        self.progress_bar.setValue(percentage)
        self.status_label.set_info(f"正在转换... ({current}/{total})")
    
    def update_file_status(self, file_path, success, error_msg):
        """更新文件状态"""
        rel_path = os.path.relpath(file_path, self.folder_path_label.text())
        
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == rel_path:
                if success:
                    self.file_list.update_status(item, "成功")
                else:
                    self.file_list.update_status(item, f"失败: {error_msg}")
                break
    
    def conversion_finished(self, success_count, fail_count):
        """转换完成后的处理"""
        self.status_label.set_success(f"转换完成！成功 {success_count} 个, 失败 {fail_count} 个")
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.select_folder_btn.setEnabled(True)
        self.conversion_thread = None

    def closeEvent(self, event):
        """关闭窗口事件"""
        if self.conversion_thread and self.conversion_thread.isRunning():
            reply = QMessageBox.question(self, '确认退出', '转换仍在进行中，确定要退出吗？',
                                       QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                       QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.conversion_thread.stop()
                self.conversion_thread.wait() # 等待线程结束
                event.accept()
            else:
                event.ignore()
        else:
            event.accept() 