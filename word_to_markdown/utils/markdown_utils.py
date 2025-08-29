#!/usr/bin/env python
# -*- coding: utf-8 -*-

def create_table_markdown(table_data):
    """
    创建Markdown表格
    
    Args:
        table_data: 二维列表，表格数据
    
    Returns:
        str: Markdown格式的表格
    """
    if not table_data or not table_data[0]:
        return ""
    
    # 获取列数
    col_count = max(len(row) for row in table_data)
    
    # 确保所有行的列数相同
    for i in range(len(table_data)):
        while len(table_data[i]) < col_count:
            table_data[i].append("")
    
    # 创建表头行
    header_row = table_data[0]
    markdown_lines = ["| " + " | ".join(header_row) + " |"]
    
    # 创建分隔行
    separator_row = ["| " + " | ".join(["---"] * col_count) + " |"]
    markdown_lines.extend(separator_row)
    
    # 创建数据行
    for row in table_data[1:]:
        markdown_lines.append("| " + " | ".join(row) + " |")
    
    return "\n".join(markdown_lines)

def escape_markdown(text):
    """
    转义Markdown特殊字符
    
    Args:
        text: 原始文本
    
    Returns:
        str: 转义后的文本
    """
    # Markdown特殊字符: \ ` * _ { } [ ] ( ) # + - . !
    special_chars = ['\\', '`', '*', '_', '{', '}', '[', ']', '(', ')', '#', '+', '-', '.', '!']
    
    for char in special_chars:
        text = text.replace(char, '\\' + char)
    
    return text

def format_heading(text, level=1):
    """
    格式化标题
    
    Args:
        text: 标题文本
        level: 标题级别 (1-6)
    
    Returns:
        str: Markdown格式的标题
    """
    level = max(1, min(level, 6))  # 确保级别在1-6之间
    return '#' * level + ' ' + text

def format_list_item(text, ordered=False, level=0):
    """
    格式化列表项
    
    Args:
        text: 列表项文本
        ordered: 是否为有序列表
        level: 缩进级别
    
    Returns:
        str: Markdown格式的列表项
    """
    indent = '  ' * level
    if ordered:
        return f"{indent}1. {text}"
    else:
        return f"{indent}- {text}"

def format_code_block(code, language=''):
    """
    格式化代码块
    
    Args:
        code: 代码内容
        language: 代码语言
    
    Returns:
        str: Markdown格式的代码块
    """
    return f"```{language}\n{code}\n```"

def format_image(alt_text, image_path):
    """
    格式化图片
    
    Args:
        alt_text: 替代文本
        image_path: 图片路径
    
    Returns:
        str: Markdown格式的图片
    """
    return f"![{alt_text}]({image_path})" 