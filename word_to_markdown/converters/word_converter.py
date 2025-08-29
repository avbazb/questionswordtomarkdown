#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import re
import docx
import win32com.client
import pythoncom
import tempfile
import uuid
import time
import shutil
import subprocess
from PIL import Image
from utils.image_utils import save_image, resize_image_keep_ratio, compute_image_hash, hamming_distance
from utils.markdown_utils import create_table_markdown, escape_markdown
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

# 运行带超时的任务；超时则记录并返回None
def run_with_timeout(func, timeout_seconds, step_desc, skipped_list):
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(func)
            return future.result(timeout=timeout_seconds)
    except FuturesTimeoutError:
        skipped_list.append(f"超时跳过: {step_desc} (>{timeout_seconds}s)")
        print(f"超时跳过: {step_desc} (>{timeout_seconds}s)")
        return None
    except Exception as e:
        skipped_list.append(f"出错跳过: {step_desc} - {e}")
        print(f"出错跳过: {step_desc} - {e}")
        return None

class WordConverter:
    """
    Word文档转换器，将Word文档转换为Markdown格式
    """
    def __init__(self):
        pass
    
    def convert(self, word_app, input_path, output_path):
        """
        使用提供的Word应用实例转换Word文档为Markdown
        
        Args:
            word_app: 已经初始化的Word应用实例
            input_path: 输入文件路径
            output_path: 输出文件路径
            
        Returns:
            bool: 转换是否成功
        """
        doc = None
        temp_dir = None
        skipped_steps = []
        try:
            # 创建图片存储目录和临时目录
            image_dir = os.path.splitext(output_path)[0] + "_images"
            os.makedirs(image_dir, exist_ok=True)
            temp_dir = tempfile.mkdtemp()

            # 首先直接从Word文档中提取原始图片
            self._extract_original_images_from_docx(input_path, image_dir)
            
            # 从docx解析图片在文档中的出现顺序（基于rels映射）
            image_sequence = self._get_docx_image_sequence(input_path)

            # 使用传入的Word实例打开文档
            doc = word_app.Documents.Open(os.path.abspath(input_path))
            
            # 导出为过滤后的HTML，让Word决定编码
            html_path = os.path.join(temp_dir, "temp.html")
            doc.SaveAs2(os.path.abspath(html_path), FileFormat=10)
            
            # 处理HTML并转换为Markdown（携带跳过列表）
            md_content = self._convert_html_to_markdown(html_path, image_dir, output_path, image_sequence, skipped_steps)
            
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(md_content)
            
            # 若有跳过项，落地侧边日志
            if skipped_steps:
                skipped_log = output_path + ".skipped.txt"
                with open(skipped_log, "w", encoding="utf-8") as sf:
                    sf.write("\n".join(skipped_steps))
                print(f"已写出跳过项列表: {os.path.basename(skipped_log)} (共{len(skipped_steps)}项)")
            
            return True
            
        except Exception as e:
            print(f"处理Word文档 '{os.path.basename(input_path)}' 时出错: {str(e)}")
            return False
            
        finally:
            # 只关闭文档，不退出Word应用
            if doc:
                try:
                    doc.Close(SaveChanges=False)
                except pythoncom.com_error as e:
                    print(f"关闭Word文档时发生COM错误: {e}")
            
            if temp_dir and os.path.exists(temp_dir):
                try:
                    shutil.rmtree(temp_dir)
                except Exception as e:
                    print(f"清理临时目录时出错: {e}")

    def _detect_html_encoding(self, file_path):
        """
        从HTML文件的<meta>标签中检测编码
        """
        try:
            with open(file_path, 'rb') as f:
                content_bytes = f.read(1024)
            
            try:
                prelim_content = content_bytes.decode('utf-8')
            except UnicodeDecodeError:
                prelim_content = content_bytes.decode('gbk', errors='ignore')
            
            meta_match = re.search(r'<meta.*?charset([\s=\"\']+)([\w-]+)', prelim_content, re.IGNORECASE)
            if meta_match:
                encoding = meta_match.group(2).lower()
                if encoding in ['gb2312', 'gb_2312-80', 'windows-936', 'x-cp20936']:
                    return 'gbk'
                return encoding
        except Exception as e:
            print(f"检测编码时出错: {e}")
        
        return 'gbk'
        
    def _convert_html_to_markdown(self, html_path, image_dir, output_path, image_sequence, skipped_steps):
        """
        将HTML转换为Markdown格式，处理图片和表格
        """
        import html2text
        from bs4 import BeautifulSoup
        import zipfile
        import time
        
        # 检测HTML编码
        encoding = self._detect_html_encoding(html_path)
        
        with open(html_path, 'r', encoding=encoding) as f:
            html_content = f.read()
        
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # 获取HTML导出目录（Word导出时的临时图片目录）
        html_dir = os.path.dirname(html_path)
        
        # 缓存：候选图片哈希和HTML图片哈希
        candidate_hash_cache = {}
        html_hash_cache = {}
        
        # 图片匹配的占位符字典
        placeholders = {}
        
        # 序列索引（用于顺序匹配）
        seq_index = 0
        
        # 图片匹配的总体超时控制
        match_start_time = time.time()
        max_match_time = 1800  # 30分钟总超时（处理大量图片）
        processed_images = 0
        
        # 处理所有图片标签
        for img in soup.find_all('img'):
            # 检查总体超时
            if time.time() - match_start_time > max_match_time:
                print(f"图片匹配总体超时({max_match_time}s)，跳过剩余图片")
                skipped_steps.append(f"图片匹配总体超时，跳过剩余图片")
                break
            
            # 统计处理数量
            processed_images += 1
            
            # 每处理50张图片输出进度
            if processed_images % 50 == 0:
                elapsed = time.time() - match_start_time
                print(f"已处理 {processed_images} 张图片，耗时 {elapsed:.1f}s")
            
            src = img.get('src', '')
            if not src:
                continue
            
            html_img_name = os.path.basename(src)
            matched_img = None
            used_mode = None
            
            # 单张图片匹配超时控制
            img_start_time = time.time()
            max_single_img_time = 60  # 单张图片最多60秒（增加时间处理复杂图片）
            
            # 优先级1：文档顺序匹配
            if image_sequence and seq_index < len(image_sequence):
                seq_candidate = image_sequence[seq_index]
                seq_index += 1
                # 尝试多种扩展名
                base = os.path.splitext(seq_candidate)[0]
                for cand in [base + '.svg', base + '.wmf', base + '.png', base + '.jpg', seq_candidate]:
                    cand_path = os.path.join(image_dir, cand)
                    if os.path.exists(cand_path):
                        matched_img = cand
                        used_mode = f'seq->{seq_candidate}'
                        break
            
            # 优先级2：HTML src编号匹配（带超时）
            if not matched_img:
                if time.time() - img_start_time > max_single_img_time:
                    print(f"单张图片匹配超时: {html_img_name}")
                    skipped_steps.append(f"单张图片匹配超时: {html_img_name}")
                    continue
                
                match = re.search(r'image(\d+)', html_img_name)
                if match:
                    tried_number = int(match.group(1))
                    def find_by_number():
                        search_start = time.time()
                        local_matched = None
                        # 限制搜索时间和文件数量
                        img_files = os.listdir(image_dir)
                        for i, img_file in enumerate(img_files):
                            if time.time() - search_start > 20:  # 20秒搜索超时
                                break
                            if i > 1000:  # 最多搜索1000个文件
                                break
                            file_match = re.search(r'image(\d+)', img_file)
                            if file_match and int(file_match.group(1)) == tried_number:
                                if img_file.endswith('.svg'):
                                    local_matched = img_file
                                    break
                                elif local_matched is None:
                                    local_matched = img_file
                        return local_matched
                    matched_try = run_with_timeout(find_by_number, 30.0, f"编号匹配 {html_img_name}", skipped_steps)
                    if matched_try:
                        matched_img = matched_try
                        used_mode = f'src#{tried_number}' if matched_img else 'src-miss'
                else:
                    used_mode = 'no-src'
            
            # 优先级3：内容哈希匹配（带超时和优化）
            if not matched_img:
                if time.time() - img_start_time > max_single_img_time:
                    print(f"单张图片匹配超时(哈希前): {html_img_name}")
                    skipped_steps.append(f"单张图片匹配超时(哈希前): {html_img_name}")
                    continue
                
                def content_match():
                    hash_start = time.time()
                    # 计算HTML导出目录下该img的实际文件（Word导出的临时图）
                    html_img_path = os.path.join(html_dir, src)
                    if not os.path.exists(html_img_path):
                        html_img_path = os.path.join(html_dir, 'temp_files', os.path.basename(src))
                    
                    if not os.path.exists(html_img_path):
                        return None, None
                    
                    # 使用缓存避免重复计算
                    html_key = os.path.basename(html_img_path)
                    if html_key in html_hash_cache:
                        target_hash, tw, th = html_hash_cache[html_key]
                        tmp_to_cleanup = None
                    else:
                        if time.time() - hash_start > 30:  # 哈希计算30秒超时
                            return None, None
                        target_hash, tw, th, tmp_to_cleanup = compute_image_hash(html_img_path)
                        html_hash_cache[html_key] = (target_hash, tw, th)
                    
                    if target_hash == 0:
                        return None, None
                    
                    # 获取候选文件列表（排除SVG文件，避免PIL处理错误）
                    all_files = os.listdir(image_dir)
                    cand_files = [f for f in all_files if re.match(r'image\d+\.(wmf|png|jpg|jpeg)$', f, re.IGNORECASE)]  # 排除SVG文件
                    best = (1e9, None)
                    
                    if tw > 0 and th > 0:
                        for i, cf in enumerate(cand_files):
                            if time.time() - hash_start > 45:  # 总哈希时间45秒超时
                                break
                            if i > 500:  # 最多比较500个候选（增加数量）
                                break
                                
                            if cf in candidate_hash_cache:
                                ch, cw, chh = candidate_hash_cache[cf]
                            else:
                                cand_path = os.path.join(image_dir, cf)
                                ch, cw, chh, _ = compute_image_hash(cand_path)
                                candidate_hash_cache[cf] = (ch, cw, chh)
                            if ch == 0:
                                continue
                            dist = hamming_distance(target_hash, ch)
                            size_penalty = abs(cw - tw) + abs(chh - th)
                            score = dist * 10 + size_penalty // 5
                            if score < best[0]:
                                best = (score, cf)
                            
                            # 如果找到非常好的匹配，提前退出
                            if score < 5:
                                break
                    
                    if best[1]:
                        return best[1], f'hash({best[0]})'
                    return None, None
                cm_res = run_with_timeout(content_match, 60.0, f"内容匹配 {html_img_name}", skipped_steps)
                if cm_res:
                    matched_img, used_mode = cm_res
            
            if matched_img:
                try:
                    # 处理图片引用逻辑
                    if matched_img.lower().endswith('.wmf'):
                        # WMF文件直接引用对应的SVG文件名
                        svg_name = os.path.splitext(matched_img)[0] + '.svg'
                        rel_img_path = os.path.relpath(os.path.join(image_dir, svg_name), os.path.dirname(output_path)).replace('\\', '/')
                        placeholder = f"__PLACEHOLDER_{uuid.uuid4().hex}__"
                        markdown_tag = f"![公式]({rel_img_path})"
                        placeholders[placeholder] = markdown_tag
                        img.replace_with(soup.new_string(placeholder))
                        print(f"匹配图片 [{used_mode}] {html_img_name} -> {matched_img} (引用SVG: {svg_name})")
                    elif matched_img.lower().endswith(('.png', '.jpg', '.jpeg')):
                        # PNG等图片保持原文件，但显示大小缩小1/3
                        rel_img_path = os.path.relpath(os.path.join(image_dir, matched_img), os.path.dirname(output_path)).replace('\\', '/')
                        placeholder = f"__PLACEHOLDER_{uuid.uuid4().hex}__"
                        # 获取图片实际尺寸来计算1/3大小
                        try:
                            # 确保文件存在且是支持的格式
                            if os.path.exists(img_full_path) and matched_img.lower().endswith(('.png', '.jpg', '.jpeg')):
                                from PIL import Image
                                with Image.open(img_full_path) as pil_img:
                                    width, height = pil_img.size
                                    new_width = int(width * 2 / 3)  # 缩小1/3，即显示2/3大小
                                    markdown_tag = f'<img src="{rel_img_path}" alt="图片" width="{new_width}">'
                            else:
                                # 文件不存在或不支持，使用默认markdown语法
                                markdown_tag = f"![图片]({rel_img_path})"
                        except Exception:
                            # 如果无法获取尺寸，使用默认的markdown语法
                            markdown_tag = f"![图片]({rel_img_path})"
                        placeholders[placeholder] = markdown_tag
                        img.replace_with(soup.new_string(placeholder))
                        print(f"匹配图片 [{used_mode}] {html_img_name} -> {matched_img} (PNG缩小1/3显示)")
                    elif matched_img.lower().endswith('.svg'):
                        # SVG文件直接引用，不需要尺寸处理
                        rel_img_path = os.path.relpath(os.path.join(image_dir, matched_img), os.path.dirname(output_path)).replace('\\', '/')
                        placeholder = f"__PLACEHOLDER_{uuid.uuid4().hex}__"
                        markdown_tag = f"![公式]({rel_img_path})"
                        placeholders[placeholder] = markdown_tag
                        img.replace_with(soup.new_string(placeholder))
                        print(f"匹配图片 [{used_mode}] {html_img_name} -> {matched_img} (SVG直接引用)")
                    else:
                        # 其他格式图片保持原样
                        rel_img_path = os.path.relpath(os.path.join(image_dir, matched_img), os.path.dirname(output_path)).replace('\\', '/')
                        placeholder = f"__PLACEHOLDER_{uuid.uuid4().hex}__"
                        markdown_tag = f"![图片]({rel_img_path})"
                        placeholders[placeholder] = markdown_tag
                        img.replace_with(soup.new_string(placeholder))
                        print(f"匹配图片 [{used_mode}] {html_img_name} -> {matched_img}")
                except Exception as e:
                    print(f"处理图片时出错: {src} -> {e}")
            else:
                print(f"未找到匹配的图片: {html_img_name}")
                skipped_steps.append(f"未匹配图片: {html_img_name}")
        
        print(f"图片匹配完成，处理了 {processed_images} 张图片，耗时 {time.time() - match_start_time:.1f}s")
        
        # 处理表格（简化图片匹配逻辑，重用已有缓存）
        table_index = 0
        table_start_time = time.time()
        max_table_time = 600  # 表格处理最多10分钟（增加时间处理大量表格）
        
        for table in soup.find_all('table'):
            # 检查表格处理总体超时
            if time.time() - table_start_time > max_table_time:
                print(f"表格处理超时({max_table_time}s)，跳过剩余表格")
                skipped_steps.append(f"表格处理超时，跳过剩余表格")
                break
            table_index += 1
            table_data = []
            for tr in table.find_all('tr'):
                row = []
                for td in tr.find_all(['td', 'th']):
                    # 处理单元格中的图片
                    cell_content = ""
                    for element in td.children:
                        if hasattr(element, 'name') and element.name == 'img':
                            src = element.get('src', '')
                            if src:
                                html_img_name = os.path.basename(src)
                                matched_img = None
                                used_mode = None
                                
                                # 简化的匹配逻辑：优先序列，然后编号，跳过复杂的哈希匹配
                                if image_sequence and seq_index < len(image_sequence):
                                    seq_candidate = image_sequence[seq_index]
                                    seq_index += 1
                                    base = os.path.splitext(seq_candidate)[0]
                                    for cand in [base + '.svg', base + '.wmf', base + '.png', base + '.jpg', seq_candidate]:
                                        cand_path = os.path.join(image_dir, cand)
                                        if os.path.exists(cand_path):
                                            matched_img = cand
                                            used_mode = f'seq->{seq_candidate}'
                                            break
                                
                                # 简化的编号匹配
                                if not matched_img:
                                    match = re.search(r'image(\d+)', html_img_name)
                                    if match:
                                        tried_number = int(match.group(1))
                                        # 直接搜索，不用超时包装
                                        for img_file in os.listdir(image_dir)[:500]:  # 增加搜索数量
                                            file_match = re.search(r'image(\d+)', img_file)
                                            if file_match and int(file_match.group(1)) == tried_number:
                                                if img_file.endswith('.svg'):
                                                    matched_img = img_file
                                                    used_mode = f'src#{tried_number}'
                                                    break
                                                elif matched_img is None:
                                                    matched_img = img_file
                                                    used_mode = f'src#{tried_number}'

                                if matched_img:
                                    # 表格中的图片处理逻辑与主要逻辑保持一致
                                    if matched_img.lower().endswith('.wmf'):
                                        # WMF文件直接引用对应的SVG文件名
                                        svg_name = os.path.splitext(matched_img)[0] + '.svg'
                                        rel_img_path = os.path.relpath(os.path.join(image_dir, svg_name), os.path.dirname(output_path)).replace('\\', '/')
                                        cell_content += f"![公式]({rel_img_path})"
                                        print(f"表格中匹配图片 [{used_mode}] {html_img_name} -> {matched_img} (引用SVG: {svg_name})")
                                    elif matched_img.lower().endswith(('.png', '.jpg', '.jpeg')):
                                        # PNG等图片保持原文件，但显示大小缩小1/3
                                        rel_img_path = os.path.relpath(os.path.join(image_dir, matched_img), os.path.dirname(output_path)).replace('\\', '/')
                                        try:
                                            img_full_path = os.path.join(image_dir, matched_img)
                                            # 确保文件存在且是支持的格式
                                            if os.path.exists(img_full_path) and matched_img.lower().endswith(('.png', '.jpg', '.jpeg')):
                                                from PIL import Image
                                                with Image.open(img_full_path) as pil_img:
                                                    width, height = pil_img.size
                                                    new_width = int(width * 2 / 3)  # 缩小1/3，即显示2/3大小
                                                    cell_content += f'<img src="{rel_img_path}" alt="图片" width="{new_width}">'
                                            else:
                                                cell_content += f"![图片]({rel_img_path})"
                                        except Exception:
                                            cell_content += f"![图片]({rel_img_path})"
                                        print(f"表格中匹配图片 [{used_mode}] {html_img_name} -> {matched_img} (PNG缩小1/3显示)")
                                    elif matched_img.lower().endswith('.svg'):
                                        # SVG文件直接引用，不需要尺寸处理
                                        rel_img_path = os.path.relpath(os.path.join(image_dir, matched_img), os.path.dirname(output_path)).replace('\\', '/')
                                        cell_content += f"![公式]({rel_img_path})"
                                        print(f"表格中匹配图片 [{used_mode}] {html_img_name} -> {matched_img} (SVG直接引用)")
                                    else:
                                        # 其他格式图片保持原样
                                        rel_img_path = os.path.relpath(os.path.join(image_dir, matched_img), os.path.dirname(output_path)).replace('\\', '/')
                                        cell_content += f"![图片]({rel_img_path})"
                                        print(f"表格中匹配图片 [{used_mode}] {html_img_name} -> {matched_img}")
                                else:
                                    print(f"表格中未找到匹配的图片: {html_img_name}")
                                    skipped_steps.append(f"未匹配表格图片: {html_img_name}")
                        else:
                            # 普通文本内容
                            if hasattr(element, 'get_text'):
                                cell_content += element.get_text(strip=True)
                            else:
                                cell_content += str(element).strip()
                    
                    row.append(cell_content.strip())
                table_data.append(row)
            
            if table_data:
                md_table = create_table_markdown(table_data)
                placeholder = f"__PLACEHOLDER_{uuid.uuid4().hex}__"
                placeholders[placeholder] = md_table
                table.replace_with(soup.new_string(placeholder))

        h = html2text.HTML2Text()
        h.body_width = 0
        h.ignore_images = True
        h.ignore_tables = True

        md_content = h.handle(str(soup))
        
        for placeholder, replacement in placeholders.items():
            md_content = md_content.replace(placeholder, replacement)

        md_content = re.sub(r'\n{3,}', '\n\n', md_content).strip()
        md_content = md_content.replace('****', '')
        
        # 统一题号格式：将"数字."或"数字．"统一为"数字\."
        md_content = re.sub(r'^(\d+)[\.．]\s*', r'\1\\. ', md_content, flags=re.MULTILINE)
        
        return md_content
    
    def _is_formula_image(self, img):
        try:
            width, height = img.size
            if height == 0 or width == 0:
                return False
            aspect_ratio = width / height
            
            if aspect_ratio < 0.1 or aspect_ratio > 20:
                return False
            
            gray_img = img.convert('L')
            pixels = list(gray_img.getdata())
            if not pixels:
                return False

            black_pixels = sum(1 for p in pixels if p < 200)
            white_pixels = len(pixels) - black_pixels
            
            if (black_pixels + white_pixels) == 0:
                return False
            
            black_ratio = black_pixels / (black_pixels + white_pixels)
            
            return 0.01 < black_ratio < 0.6
        except Exception:
            return False 


    def _extract_original_images_from_docx(self, docx_path, image_dir):
        """
        直接从Word文档的media文件夹中提取原始图片
        """
        import zipfile
        
        try:
            # Word文档实际上是一个zip文件
            with zipfile.ZipFile(docx_path, 'r') as zip_ref:
                # 获取所有文件列表
                file_list = zip_ref.namelist()
                
                # 查找media文件夹中的图片
                media_files = [f for f in file_list if f.startswith('word/media/') and not f.endswith('/')]
                
                print(f"找到 {len(media_files)} 个原始图片文件")
                
                # 复制所有图片文件
                for media_file in media_files:
                    # 获取文件名
                    filename = os.path.basename(media_file)
                    target_path = os.path.join(image_dir, filename)
                    
                    # 提取并保存文件
                    with zip_ref.open(media_file) as source:
                        with open(target_path, 'wb') as target:
                            target.write(source.read())
                    
                    print(f"提取原始图片: {filename}")
                    
        except Exception as e:
            print(f"提取原始图片时出错: {str(e)}")
            return

    def _get_docx_image_sequence(self, docx_path):
        """
        读取docx中的document.xml，按阅读顺序提取图片引用对应的media文件名序列
        返回列表，如 ['image1.png','image2.wmf', ...]
        """
        import zipfile
        from xml.etree import ElementTree as ET
        sequence = []
        try:
            with zipfile.ZipFile(docx_path, 'r') as zf:
                doc_xml = zf.read('word/document.xml')
                rels_xml = zf.read('word/_rels/document.xml.rels')
                doc_root = ET.fromstring(doc_xml)
                rels_root = ET.fromstring(rels_xml)
                # 建立rId -> target 映射
                rid_to_target = {}
                ns_r = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
                for rel in rels_root:
                    r_id = rel.attrib.get('Id') or rel.attrib.get(ns_r+'id')
                    target = rel.attrib.get('Target')
                    if r_id and target and target.startswith('media/'):
                        rid_to_target[r_id] = os.path.basename(target)
                # 遍历整个document，保持原始顺序，抓取a:blip与v:imagedata
                NS = {
                    'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
                    'a':'http://schemas.openxmlformats.org/drawingml/2006/main',
                    'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
                    'v':'urn:schemas-microsoft-com:vml'
                }
                for elem in doc_root.iter():
                    tag = elem.tag
                    # a:blip
                    if tag.endswith('}blip'):
                        rid = elem.attrib.get('{%s}embed' % NS['r']) or elem.attrib.get('{%s}link' % NS['r'])
                        if rid and rid in rid_to_target:
                            sequence.append(rid_to_target[rid])
                    # v:imagedata（老式VML图片/MathType常见）
                    elif tag.endswith('}imagedata'):
                        rid = elem.attrib.get('{%s}id' % NS['r'])
                        if rid and rid in rid_to_target:
                            sequence.append(rid_to_target[rid])
        except Exception as e:
            print(f'解析图片顺序失败: {e}')
        return sequence 