#!/usr/bin/env python
# -*- coding: utf-8 -*-

from PyQt6.QtWidgets import QPushButton, QLabel, QListWidget, QListWidgetItem
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QPalette

class RoundedButton(QPushButton):
    """
    圆角按钮
    """
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setStyleSheet("""
            QPushButton {
                background-color: #a6c7ff;
                color: #333333;
                border-radius: 16px;
                padding: 10px 20px;
                font-weight: bold;
                border: none;
            }
            QPushButton:hover {
                background-color: #84b5ff;
            }
            QPushButton:pressed {
                background-color: #6da3ff;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #888888;
            }
        """)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(40)


class StatusLabel(QLabel):
    """
    状态标签
    """
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setStyleSheet("""
            QLabel {
                padding: 10px;
                border-radius: 10px;
                background-color: #f0f0f0;
            }
        """)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
    
    def set_info(self, text):
        """设置信息状态"""
        self.setText(text)
        self.setStyleSheet("""
            QLabel {
                padding: 10px;
                border-radius: 10px;
                background-color: #f0f0f0;
                color: #333333;
            }
        """)
    
    def set_success(self, text):
        """设置成功状态"""
        self.setText(text)
        self.setStyleSheet("""
            QLabel {
                padding: 10px;
                border-radius: 10px;
                background-color: #d4edda;
                color: #155724;
            }
        """)
    
    def set_warning(self, text):
        """设置警告状态"""
        self.setText(text)
        self.setStyleSheet("""
            QLabel {
                padding: 10px;
                border-radius: 10px;
                background-color: #fff3cd;
                color: #856404;
            }
        """)
    
    def set_error(self, text):
        """设置错误状态"""
        self.setText(text)
        self.setStyleSheet("""
            QLabel {
                padding: 10px;
                border-radius: 10px;
                background-color: #f8d7da;
                color: #721c24;
            }
        """)


class FileListWidget(QListWidget):
    """
    文件列表控件
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlternatingRowColors(True)
        self.setStyleSheet("""
            QListWidget {
                border-radius: 10px;
                background-color: #f8f9fa;
                padding: 5px;
            }
            QListWidget::item {
                border-radius: 5px;
                padding: 5px;
                margin: 2px 0px;
            }
            QListWidget::item:alternate {
                background-color: #f0f0f0;
            }
            QListWidget::item:selected {
                background-color: #d6e4ff;
                color: #333333;
            }
        """)
    
    def add_file(self, file_path, status="待转换"):
        """添加文件到列表"""
        item = QListWidgetItem(f"{file_path} - {status}")
        item.setData(Qt.ItemDataRole.UserRole, file_path)
        self.addItem(item)
        return item
    
    def update_status(self, item, status):
        """更新文件状态"""
        file_path = item.data(Qt.ItemDataRole.UserRole)
        item.setText(f"{file_path} - {status}")
        
        # 根据状态设置不同的颜色
        if status == "成功":
            item.setForeground(QColor("#155724"))
        elif status.startswith("失败"):
            item.setForeground(QColor("#721c24"))
        else:
            item.setForeground(QColor("#333333")) 