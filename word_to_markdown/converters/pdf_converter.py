#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import re
import fitz  # PyMuPDF
from PIL import Image
import io
import uuid
import numpy as np
from utils.image_utils import save_image, resize_image_keep_ratio, detect_formula
from utils.markdown_utils import create_table_markdown, escape_markdown

class PDFConverter:
    """
    PDF文档转换器，将PDF文档转换为Markdown格式
    """
    def __init__(self):
        self.formula_count = 0
        self.image_count = 0
    
    def convert(self, input_path, output_path):
        """
        转换PDF文档为Markdown
        
        Args:
            input_path: 输入文件路径
            output_path: 输出文件路径
            
        Returns:
            bool: 转换是否成功
        """
        try:
            # 重置计数器
            self.formula_count = 0
            self.image_count = 0
            
            # 创建图片存储目录
            image_dir = os.path.splitext(output_path)[0] + "_images"
            os.makedirs(image_dir, exist_ok=True)
            
            # 打开PDF文档
            pdf_document = fitz.open(input_path)
            
            # 初始化Markdown内容
            md_content = []
            
            # 处理每一页
            for page_num, page in enumerate(pdf_document):
                # 提取文本
                text = page.get_text("text")
                
                # 提取图片和可能的公式
                image_list = self._extract_images(page, image_dir, page_num)
                
                # 提取数学公式区域作为图像
                formula_images = self._extract_math_formulas(page, image_dir, page_num)
                image_list.extend(formula_images)
                
                # 处理文本结构
                md_text = self._process_text(text)
                if md_text:
                    md_content.append(md_text)
                
                # 添加提取的图片到Markdown内容
                for img_info in image_list:
                    img_path, is_formula = img_info
                    rel_img_path = os.path.relpath(img_path, os.path.dirname(output_path))
                    rel_img_path = rel_img_path.replace('\\', '/')
                    
                    if is_formula:
                        md_content.append(f"\n![公式]({rel_img_path})\n")
                    else:
                        md_content.append(f"\n![图片]({rel_img_path})\n")
            
            # 将内容写入Markdown文件
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(md_content))
            
            return True
            
        except Exception as e:
            print(f"转换PDF文档时出错: {str(e)}")
            return False
    
    def _extract_math_formulas(self, page, image_dir, page_num):
        """
        提取数学公式区域作为图像
        """
        formula_images = []
        
        # 获取页面文本块
        blocks = page.get_text("dict")["blocks"]
        
        # 识别可能的公式区域
        for block in blocks:
            # 只处理文本块
            if block["type"] != 0:
                continue
            
            # 检查是否为公式
            if self._is_math_formula(block):
                try:
                    # 获取块的边界
                    rect = fitz.Rect(block["bbox"])
                    # 扩展一点边界以确保完整捕获
                    rect.x0 -= 5
                    rect.y0 -= 5
                    rect.x1 += 5
                    rect.y1 += 5
                    
                    # 将区域渲染为图像 - 使用更高的分辨率保证文字清晰
                    self.formula_count += 1
                    img_path = os.path.join(image_dir, f"formula_{self.formula_count}.png")
                    # 使用更高的缩放因子保证公式中文字的清晰度
                    pix = page.get_pixmap(matrix=fitz.Matrix(4, 4), clip=rect)  # 4x放大以获得更高的文字清晰度
                    pix.save(img_path)
                    
                    formula_images.append((img_path, True))
                except Exception as e:
                    print(f"提取公式时出错: {str(e)}")
        
        return formula_images
    
    def _is_math_formula(self, block):
        """
        检查文本块是否为数学公式
        """
        if "lines" not in block:
            return False
        
        # 提取文本
        text = ""
        for line in block["lines"]:
            for span in line["spans"]:
                text += span["text"]
        
        # 如果文本为空，则不是公式
        if not text.strip():
            return False
        
        # 数学公式特征
        math_symbols = set("+-*/=≠<>≤≥±∓×÷∙∘∧∨⊕⊗⊂⊃⊆⊇∈∉∋∌∪∩∖∆∇∏∑√∛∜∫∬∭∮∯∰∱∲∳")
        greek_letters = set("αβγδεζηθικλμνξοπρστυφχψωΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ")
        
        # 计算数学符号和希腊字母的比例
        text_chars = set(text)
        math_ratio = len(text_chars.intersection(math_symbols)) / len(text) if text else 0
        greek_ratio = len(text_chars.intersection(greek_letters)) / len(text) if text else 0
        
        # 检查是否包含常见的数学模式
        has_fraction = '/' in text and re.search(r'\d+\s*/\s*\d+', text)
        has_superscript = bool(re.search(r'[a-zA-Z0-9]\^[a-zA-Z0-9]', text))
        has_subscript = bool(re.search(r'[a-zA-Z0-9]_[a-zA-Z0-9]', text))
        has_equation = '=' in text
        
        # 检查是否有特殊布局（公式通常有特殊的间距）
        special_layout = False
        if "lines" in block and len(block["lines"]) == 1:
            line = block["lines"][0]
            if len(line["spans"]) > 1:
                # 检查span之间的间距是否不均匀
                positions = [span["origin"][0] for span in line["spans"]]
                if positions:
                    diffs = [positions[i+1] - positions[i] for i in range(len(positions)-1)]
                    if diffs and max(diffs) > 2 * min(diffs):
                        special_layout = True
        
        # 综合判断
        return (math_ratio > 0.1 or 
                greek_ratio > 0.05 or 
                has_fraction or 
                has_superscript or 
                has_subscript or 
                (has_equation and len(text) < 50) or
                special_layout)
    
    def _process_text(self, text):
        """
        处理PDF提取的文本
        """
        if not text.strip():
            return ""
        
        # 分割成行
        lines = text.split('\n')
        processed_lines = []
        current_paragraph = []
        
        for line in lines:
            line = line.strip()
            if not line:
                # 空行表示段落结束
                if current_paragraph:
                    processed_lines.append(' '.join(current_paragraph))
                    current_paragraph = []
                continue
            
            # 检查是否为标题（基于简单启发式）
            if len(line) < 100 and (line.isupper() or self._is_likely_heading(line)):
                # 先处理之前的段落
                if current_paragraph:
                    processed_lines.append(' '.join(current_paragraph))
                    current_paragraph = []
                
                # 添加标题
                heading_level = self._estimate_heading_level(line)
                processed_lines.append(f"{'#' * heading_level} {line}")
            
            # 检查是否为列表项
            elif line.startswith('•') or line.startswith('-') or re.match(r'^\d+[\.．]', line):
                # 先处理之前的段落
                if current_paragraph:
                    processed_lines.append(' '.join(current_paragraph))
                    current_paragraph = []
                
                # 检查是否为题号格式
                question_match = re.match(r'^(\d+)[\.．](.*)$', line)
                if question_match:
                    # 题号格式：统一为"数字\."的格式
                    question_num = question_match.group(1)
                    question_content = question_match.group(2).strip()
                    processed_lines.append(f"{question_num}\. {question_content}")
                else:
                    # 普通列表项
                    processed_lines.append(f"- {line.lstrip('•-0123456789. ')}")
            
            # 检查是否包含公式（这些将被单独处理为图像）
            elif self._contains_math_formula(line):
                # 先处理之前的段落
                if current_paragraph:
                    processed_lines.append(' '.join(current_paragraph))
                    current_paragraph = []
                
                # 跳过包含公式的行，因为它们将作为图像处理
                continue
            
            else:
                # 普通段落文本
                current_paragraph.append(line)
        
        # 处理最后一个段落
        if current_paragraph:
            processed_lines.append(' '.join(current_paragraph))
        
        # 连接处理后的行
        return '\n\n'.join(processed_lines)
    
    def _contains_math_formula(self, line):
        """
        检查文本行是否包含数学公式
        """
        # 数学符号
        math_symbols = "+-*/=≠<>≤≥±∓×÷∙∘∧∨⊕⊗⊂⊃⊆⊇∈∉∋∌∪∩∖∆∇∏∑√∛∜∫∬∭∮∯∰∱∲∳"
        
        # 计算数学符号的数量
        symbol_count = sum(1 for c in line if c in math_symbols)
        
        # 如果数学符号比例较高，可能是公式
        if len(line) > 0 and symbol_count / len(line) > 0.1:
            return True
        
        # 检查常见公式模式
        patterns = [
            r'\d+\s*/\s*\d+',  # 分数
            r'[a-zA-Z0-9]\^[a-zA-Z0-9]',  # 上标
            r'[a-zA-Z0-9]_[a-zA-Z0-9]',  # 下标
            r'\\[a-zA-Z]+',  # LaTeX命令
            r'\$.*?\$',  # LaTeX公式
        ]
        
        for pattern in patterns:
            if re.search(pattern, line):
                return True
        
        return False
    
    def _is_likely_heading(self, line):
        """
        检查文本行是否可能是标题
        """
        # 标题通常较短
        if len(line) > 100:
            return False
        
        # 标题通常以冒号结尾或没有标点符号结尾
        if line.endswith(':') or not line[-1] in '.!?;,':
            return True
        
        # 标题通常不包含太多标点符号
        punct_count = sum(1 for c in line if c in '.!?;,')
        if punct_count <= 1:
            return True
        
        return False
    
    def _estimate_heading_level(self, line):
        """
        估计标题级别
        """
        # 简单启发式：基于长度和内容
        if len(line) < 20:
            return 1
        elif len(line) < 40:
            return 2
        else:
            return 3
    
    def _extract_images(self, page, image_dir, page_num):
        """
        从PDF页面提取图片和公式
        """
        image_list = []
        
        # 获取页面上的图像对象
        image_list = self._extract_images_from_page(page, image_dir, page_num)
        
        # 尝试识别页面上的公式区域
        formula_images = self._extract_formulas(page, image_dir, page_num)
        image_list.extend(formula_images)
        
        # 如果没有找到图像对象，尝试将整页渲染为图像（对于扫描PDF）
        if not image_list and self._is_scanned_page(page):
            img_path = os.path.join(image_dir, f"page_{page_num + 1}.png")
            # 扫描页面通常包含文字，使用更高分辨率
            pix = page.get_pixmap(matrix=fitz.Matrix(3, 3))  # 3x放大以获得更好的文字清晰度
            pix.save(img_path)
            image_list.append((img_path, False))
        
        return image_list
    
    def _extract_images_from_page(self, page, image_dir, page_num):
        """
        从页面提取图像对象
        """
        image_list = []
        
        # 获取页面上的图像对象
        image_dict = page.get_images(full=True)
        
        for img_index, img_info in enumerate(image_dict):
            xref = img_info[0]
            
            try:
                base_image = self._get_image_from_xref(page.parent, xref)
                if base_image:
                    self.image_count += 1
                    img_path = os.path.join(image_dir, f"image_{self.image_count}.png")
                    
                    # 检测是否为公式
                    is_formula = detect_formula(base_image)
                    
                    # 调整图像尺寸，对文字内容优化
                    if is_formula:
                        # 公式保持原尺寸，但使用文字优化参数
                        save_image(base_image, img_path, optimize_for_text=True)
                    else:
                        # 普通图片调整尺寸
                        resize_image_keep_ratio(base_image, img_path, max_width=800, max_height=600, optimize_for_text=False)
                    
                    image_list.append((img_path, is_formula))
            except Exception as e:
                print(f"提取图片时出错: {str(e)}")
        
        return image_list
    
    def _extract_formulas(self, page, image_dir, page_num):
        """
        尝试识别页面上的公式区域
        """
        formula_images = []
        
        # 获取页面文本块
        blocks = page.get_text("dict")["blocks"]
        
        for block in blocks:
            # 检查是否可能是公式（通常公式周围有空白，且字符间距特殊）
            if block["type"] == 0 and self._is_potential_formula(block):
                try:
                    # 获取块的边界
                    rect = fitz.Rect(block["bbox"])
                    # 扩展一点边界以确保完整捕获
                    rect.x0 -= 5
                    rect.y0 -= 5
                    rect.x1 += 5
                    rect.y1 += 5
                    
                    # 将区域渲染为图像 - 使用更高的分辨率保证文字清晰
                    self.formula_count += 1
                    img_path = os.path.join(image_dir, f"formula_{self.formula_count}.png")
                    # 使用更高的缩放因子保证公式中文字的清晰度
                    pix = page.get_pixmap(matrix=fitz.Matrix(4, 4), clip=rect)  # 4x放大以获得更高的文字清晰度
                    pix.save(img_path)
                    
                    formula_images.append((img_path, True))
                except Exception as e:
                    print(f"提取公式时出错: {str(e)}")
        
        return formula_images
    
    def _is_potential_formula(self, block):
        """
        检查文本块是否可能是公式
        """
        if "lines" not in block:
            return False
        
        text = ""
        for line in block["lines"]:
            for span in line["spans"]:
                text += span["text"]
        
        # 公式通常包含特殊字符
        formula_chars = set("+-*/=()[]{}^_∫∑∏√∞∆∇≈≠≤≥∈∉⊂⊃⊆⊇∪∩")
        text_chars = set(text)
        
        # 检查特殊字符的比例
        special_ratio = len(text_chars.intersection(formula_chars)) / len(text) if text else 0
        
        # 检查是否包含上下标特征
        has_subscript = bool(re.search(r'[a-zA-Z]\d', text))
        has_superscript = bool(re.search(r'[a-zA-Z]\^', text))
        
        return special_ratio > 0.1 or has_subscript or has_superscript
    
    def _get_image_from_xref(self, pdf_document, xref):
        """
        从xref获取图像
        """
        try:
            # 获取图像数据
            pix = fitz.Pixmap(pdf_document, xref)
            
            # 如果是CMYK，转换为RGB
            if pix.n - pix.alpha > 3:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            
            # 转换为PIL图像
            img_data = pix.tobytes("png")
            return Image.open(io.BytesIO(img_data))
        except Exception as e:
            print(f"获取图像时出错: {str(e)}")
            return None
    
    def _is_scanned_page(self, page):
        """
        检查页面是否为扫描页面
        """
        # 简单启发式：如果页面上的文本很少，可能是扫描页面
        text = page.get_text().strip()
        return len(text) < 100 