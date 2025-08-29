#!/usr/bin/env python
# -*- coding: utf-8 -*-

from PyQt6.QtGui import QIcon
from PyQt6.QtCore import QByteArray, QBuffer, QIODevice
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtGui import QPixmap, QPainter
from PyQt6.QtGui import QColor

def get_folder_icon():
    """
    获取文件夹图标
    """
    svg_data = """
    <svg xmlns="http://www.w3.org/2000/svg" height="24" viewBox="0 -960 960 960" width="24">
        <path fill="#a6c7ff" d="M160-160q-33 0-56.5-23.5T80-240v-480q0-33 23.5-56.5T160-800h240l80 80h320q33 0 56.5 23.5T880-640v400q0 33-23.5 56.5T800-160H160zm0-80h640v-400H447l-80-80H160v480zm0 0v-480 480z"/>
    </svg>
    """
    return _create_icon_from_svg(svg_data)

def get_start_icon():
    """
    获取开始图标
    """
    svg_data = """
    <svg xmlns="http://www.w3.org/2000/svg" height="24" viewBox="0 -960 960 960" width="24">
        <path fill="#155724" d="M320-203v-560l440 280-440 280z"/>
    </svg>
    """
    return _create_icon_from_svg(svg_data)

def get_stop_icon():
    """
    获取停止图标
    """
    svg_data = """
    <svg xmlns="http://www.w3.org/2000/svg" height="24" viewBox="0 -960 960 960" width="24">
        <path fill="#721c24" d="M320-320v-320h320v320H320z"/>
    </svg>
    """
    return _create_icon_from_svg(svg_data)

def get_success_icon():
    """
    获取成功图标
    """
    svg_data = """
    <svg xmlns="http://www.w3.org/2000/svg" height="24" viewBox="0 -960 960 960" width="24">
        <path fill="#155724" d="m424-296 282-282-56-56-226 226-114-114-56 56 170 170zm56 216q-83 0-156-31.5T197-197q-54-54-85.5-127T80-480q0-83 31.5-156T197-763q54-54 127-85.5T480-880q83 0 156 31.5T763-763q54 54 85.5 127T880-480q0 83-31.5 156T763-197q-54 54-127 85.5T480-80z"/>
    </svg>
    """
    return _create_icon_from_svg(svg_data)

def get_error_icon():
    """
    获取错误图标
    """
    svg_data = """
    <svg xmlns="http://www.w3.org/2000/svg" height="24" viewBox="0 -960 960 960" width="24">
        <path fill="#721c24" d="m336-280 144-144 144 144 56-56-144-144 144-144-56-56-144 144-144-144-56 56 144 144-144 144 56 56zM480-80q-83 0-156-31.5T197-197q-54-54-85.5-127T80-480q0-83 31.5-156T197-763q54-54 127-85.5T480-880q83 0 156 31.5T763-763q54 54 85.5 127T880-480q0 83-31.5 156T763-197q-54 54-127 85.5T480-80z"/>
    </svg>
    """
    return _create_icon_from_svg(svg_data)

def get_doc_icon():
    """
    获取文档图标
    """
    svg_data = """
    <svg xmlns="http://www.w3.org/2000/svg" height="24" viewBox="0 -960 960 960" width="24">
        <path fill="#4285f4" d="M320-240h320v-80H320v80zm0-160h320v-80H320v80zm-80 320q-33 0-56.5-23.5T160-160v-640q0-33 23.5-56.5T240-880h320l240 240v480q0 33-23.5 56.5T720-80H240zm280-560v-160H240v640h480v-480H520z"/>
    </svg>
    """
    return _create_icon_from_svg(svg_data)

def get_pdf_icon():
    """
    获取PDF图标
    """
    svg_data = """
    <svg xmlns="http://www.w3.org/2000/svg" height="24" viewBox="0 -960 960 960" width="24">
        <path fill="#e94435" d="M320-240h320v-80H320v80zm0-160h320v-80H320v80zm-80 320q-33 0-56.5-23.5T160-160v-640q0-33 23.5-56.5T240-880h320l240 240v480q0 33-23.5 56.5T720-80H240zm280-560v-160H240v640h480v-480H520z"/>
    </svg>
    """
    return _create_icon_from_svg(svg_data)

def get_markdown_icon():
    """
    获取Markdown图标
    """
    svg_data = """
    <svg xmlns="http://www.w3.org/2000/svg" height="24" viewBox="0 0 24 24" width="24">
        <path fill="#6da3ff" d="M20.56 18H3.44C2.65 18 2 17.37 2 16.59V7.41C2 6.63 2.65 6 3.44 6h17.12c.79 0 1.44.63 1.44 1.41v9.18c0 .78-.65 1.41-1.44 1.41M3.44 6.94c-.26 0-.48.21-.48.47v9.18c0 .26.22.47.48.47h17.12c.26 0 .48-.21.48-.47V7.41c0-.26-.22-.47-.48-.47H3.44M4.5 11h1.5v3.5h1V11h1.5L6 8.5m10 0l-2.5 2.5h1.5v3h1v-3h1.5"/>
    </svg>
    """
    return _create_icon_from_svg(svg_data)

def _create_icon_from_svg(svg_data):
    """
    从SVG数据创建图标
    """
    renderer = QSvgRenderer(QByteArray(svg_data.encode()))
    pixmap = QPixmap(24, 24)
    pixmap.fill(QColor(0, 0, 0, 0))  # 透明背景
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap) 