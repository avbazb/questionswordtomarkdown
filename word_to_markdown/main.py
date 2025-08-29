#!/usr/bin/env python
# -*- coding: utf-8 -*-

import sys
import os
from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow

def main():
    """
    程序入口函数
    """
    # 创建应用程序实例
    app = QApplication(sys.argv)
    
    # 设置应用程序样式
    if os.path.exists("ui/style.qss"):
        with open("ui/style.qss", "r", encoding="utf-8") as f:
            app.setStyleSheet(f.read())
    
    # 创建主窗口
    window = MainWindow()
    window.show()
    
    # 运行应用程序
    sys.exit(app.exec())

if __name__ == "__main__":
    # 确保目录结构存在
    os.makedirs("ui", exist_ok=True)
    os.makedirs("converters", exist_ok=True)
    os.makedirs("utils", exist_ok=True)
    
    # 启动程序
    main() 