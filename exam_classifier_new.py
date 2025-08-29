#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
试卷分类处理程序 - 新版本
功能：
1. 自动扫描和匹配试卷文件
2. 手动选择试卷文件
3. 解析Markdown试卷内容
4. 合并生成完整试卷集合
"""

import os
import re
import sys
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import threading
from dataclasses import dataclass
import shutil
from datetime import datetime

@dataclass
class ExamPaper:
    """试卷数据类"""
    year: str = ""
    district: str = ""
    exam_type: str = ""
    file_path: str = ""
    display_name: str = ""
    questions: List[Dict] = None
    answers: List[str] = None
    
    def __post_init__(self):
        if self.questions is None:
            self.questions = []
        if self.answers is None:
            self.answers = []


class ExamClassifierNewGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("试卷分类处理程序 - 新版本")
        self.root.geometry("1400x900")
        
        # 数据
        self.years = ["2025", "2024", "2023", "2022", "2021"]
        self.districts = [
            "海淀区", "东城区", "西城区", "朝阳区", "丰台区", "石景山区",
            "门头沟区", "房山区", "通州区", "顺义区", "昌平区", "大兴区",
            "怀柔区", "平谷区", "密云区", "延庆区"
        ]
        self.exam_types = ["上学期期末", "一模", "二模"]
        
        self.exam_papers: Dict[str, ExamPaper] = {}
        self.selected_folder = ""
        
        self.setup_ui()
        
    def setup_ui(self):
        """设置UI界面"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # 配置行列权重
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(2, weight=1)
        
        # 顶部控制区域
        control_frame = ttk.Frame(main_frame)
        control_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 打开文件夹按钮
        ttk.Button(control_frame, text="选择文件夹", 
                  command=self.select_folder).pack(side=tk.LEFT, padx=(0, 10))
        
        # 自动扫描按钮
        ttk.Button(control_frame, text="自动扫描", 
                  command=self.auto_scan).pack(side=tk.LEFT, padx=(0, 10))
        
        # 合并试卷按钮
        ttk.Button(control_frame, text="合并试卷", 
                  command=self.merge_papers).pack(side=tk.LEFT, padx=(0, 10))
        
        # 进度条
        self.progress = ttk.Progressbar(control_frame, mode='indeterminate')
        self.progress.pack(side=tk.RIGHT, padx=(10, 0))
        
        # 状态标签
        self.status_label = ttk.Label(main_frame, text="请选择文件夹开始扫描")
        self.status_label.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # 试卷列表框架
        list_frame = ttk.LabelFrame(main_frame, text="试卷列表", padding="5")
        list_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S))
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        
        # 创建Treeview
        columns = ("year", "district", "exam_type", "status", "file_path")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="tree headings")
        
        # 设置列标题和宽度
        self.tree.heading("#0", text="试卷名称")
        self.tree.heading("year", text="年份")
        self.tree.heading("district", text="区域")
        self.tree.heading("exam_type", text="考试类型")
        self.tree.heading("status", text="状态")
        self.tree.heading("file_path", text="文件路径")
        
        self.tree.column("#0", width=200)
        self.tree.column("year", width=80)
        self.tree.column("district", width=100)
        self.tree.column("exam_type", width=100)
        self.tree.column("status", width=80)
        self.tree.column("file_path", width=500)
        
        # 滚动条
        scrollbar_v = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        scrollbar_h = ttk.Scrollbar(list_frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=scrollbar_v.set, xscrollcommand=scrollbar_h.set)
        
        # 布局
        self.tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar_v.grid(row=0, column=1, sticky=(tk.N, tk.S))
        scrollbar_h.grid(row=1, column=0, sticky=(tk.W, tk.E))
        
        # 绑定双击事件
        self.tree.bind("<Double-1>", self.on_item_double_click)
        
        # 初始化所有可能的试卷组合
        self.initialize_exam_list()
    
    def initialize_exam_list(self):
        """初始化试卷列表，显示所有可能的组合"""
        for year in self.years:
            for district in self.districts:
                for exam_type in self.exam_types:
                    display_name = f"{year}年{district}{exam_type}"
                    key = f"{year}_{district}_{exam_type}"
                    
                    # 创建试卷对象
                    self.exam_papers[key] = ExamPaper(
                        year=year,
                        district=district,
                        exam_type=exam_type,
                        display_name=display_name
                    )
                    
                    # 添加到树形控件
                    self.tree.insert("", "end", iid=key, text=display_name,
                                   values=(year, district, exam_type, "未匹配", ""))
    
    def select_folder(self):
        """选择文件夹"""
        folder = filedialog.askdirectory(title="选择包含试卷的文件夹")
        if folder:
            self.selected_folder = folder
            self.status_label.config(text=f"已选择文件夹: {folder}")
    
    def auto_scan(self):
        """自动扫描文件夹中的试卷"""
        if not self.selected_folder:
            messagebox.showwarning("警告", "请先选择文件夹！")
            return
        
        # 在后台线程中执行扫描
        self.progress.start()
        self.status_label.config(text="正在扫描文件...")
        
        threading.Thread(target=self._scan_files, daemon=True).start()
    
    def _scan_files(self):
        """扫描文件的实际实现"""
        try:
            print(f"[调试] 开始扫描文件夹: {self.selected_folder}")
            matched_files = []
            total_files = 0
            
            # 递归扫描所有.md文件
            for root, dirs, files in os.walk(self.selected_folder):
                print(f"[调试] 扫描目录: {root}")
                for file in files:
                    total_files += 1
                    if file.endswith('.md'):
                        file_path = os.path.join(root, file)
                        print(f"[调试] 检查文件: {file}")
                        match_result = self._match_file(file, file_path)
                        if match_result:
                            matched_files.append(match_result)
                            print(f"[调试] 匹配成功: {file} -> {match_result[0]}")
                        else:
                            print(f"[调试] 匹配失败: {file}")
            
            print(f"[调试] 扫描完成 - 总文件: {total_files}, 匹配文件: {len(matched_files)}")
            
            # 在主线程中更新UI
            self.root.after(0, self._update_ui_after_scan, matched_files)
            
        except Exception as e:
            error_msg = str(e)
            print(f"[错误] 扫描失败: {error_msg}")
            import traceback
            traceback.print_exc()
            self.root.after(0, lambda msg=error_msg: messagebox.showerror("错误", f"扫描失败: {msg}"))
            self.root.after(0, self._stop_progress)
    
    def _match_file(self, filename: str, filepath: str) -> Optional[Tuple[str, str]]:
        """匹配文件名，返回(key, filepath)或None"""
        # 年份匹配
        year_match = None
        if "2025" in filename or "2024-2025" in filename:
            year_match = "2025"
        elif "2024" in filename or "2023-2024" in filename:
            year_match = "2024"
        elif "2023" in filename or "2022-2023" in filename:
            year_match = "2023"
        elif "2022" in filename or "2021-2022" in filename:
            year_match = "2022"
        elif "2021" in filename or "2020-2021" in filename:
            year_match = "2021"
        
        if not year_match:
            return None
        
        # 区域匹配
        district_match = None
        for district in self.districts:
            district_short = district.replace("区", "")
            if district_short in filename:
                district_match = district
                break
        
        if not district_match:
            return None
        
        # 考试类型匹配
        exam_type_match = None
        if "一模" in filename or "第一次" in filename or "三月" in filename or "3月" in filename or "四月" in filename or "4月" in filename:
            exam_type_match = "一模"
        elif "二模" in filename or ("二" in filename and ("下" in filename or "期末" in filename)) or "5月" in filename or "五月" in filename:
            exam_type_match = "二模"
        elif "上" in filename and "期末" in filename:
            exam_type_match = "上学期期末"
        
        if not exam_type_match:
            return None
        
        # 检查是否包含答案或解析
        if not ("解析版" in filename or "精品解析" in filename):
            return None
        
        key = f"{year_match}_{district_match}_{exam_type_match}"
        return (key, filepath)
    
    def _update_ui_after_scan(self, matched_files):
        """扫描完成后更新UI"""
        self._stop_progress()
        
        for key, filepath in matched_files:
            if key in self.exam_papers:
                self.exam_papers[key].file_path = filepath
                # 更新树形控件
                self.tree.set(key, "status", "已匹配")
                self.tree.set(key, "file_path", os.path.basename(filepath))
        
        self.status_label.config(text=f"扫描完成，匹配到 {len(matched_files)} 个文件")
    
    def _stop_progress(self):
        """停止进度条"""
        self.progress.stop()
    
    def on_item_double_click(self, event):
        """双击事件处理"""
        item = self.tree.selection()[0] if self.tree.selection() else None
        if not item:
            return
        
        # 手动选择文件
        file_path = filedialog.askopenfilename(
            title="选择试卷文件",
            filetypes=[("Markdown files", "*.md"), ("All files", "*.*")]
        )
        
        if file_path:
            self.exam_papers[item].file_path = file_path
            self.tree.set(item, "status", "已选择")
            self.tree.set(item, "file_path", os.path.basename(file_path))
    
    def merge_papers(self):
        """合并试卷"""
        # 检查是否有已匹配的试卷
        matched_papers = [paper for paper in self.exam_papers.values() 
                         if paper.file_path]
        
        if not matched_papers:
            messagebox.showwarning("警告", "没有找到已匹配的试卷文件！")
            return
        
        # 在后台线程中处理
        self.progress.start()
        self.status_label.config(text="正在处理试卷并合并...")
        
        threading.Thread(target=self._merge_papers_worker, 
                        args=(matched_papers,), daemon=True).start()
    
    def _merge_papers_worker(self, papers: List[ExamPaper]):
        """合并试卷的工作线程"""
        try:
            print(f"[调试] 开始合并试卷，处理 {len(papers)} 个试卷")
            processor = MarkdownProcessor()
            merger = PaperMerger()
            
            # 处理每个试卷
            processed_count = 0
            for i, paper in enumerate(papers):
                if paper.file_path:
                    print(f"[调试] 处理第 {i+1} 个试卷: {paper.display_name}")
                    print(f"[调试] 文件路径: {paper.file_path}")
                    
                    try:
                        questions, answers = processor.parse_markdown(paper.file_path)
                        paper.questions = questions
                        paper.answers = answers
                        processed_count += 1
                        print(f"[调试] 成功解析 {len(questions)} 个题目, {len(answers)} 个答案")
                    except Exception as e:
                        print(f"[错误] 解析试卷失败: {paper.display_name} - {str(e)}")
                        continue
            
            print(f"[调试] 成功处理 {processed_count} 个试卷，开始合并")
            
            # 创建输出文件夹
            current_time = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_folder = os.path.join(os.getcwd(), current_time)
            
            # 合并试卷
            merger.merge_papers([p for p in papers if p.questions], output_folder)
            
            print(f"[调试] 试卷合并完成: {output_folder}")
            self.root.after(0, lambda path=output_folder: messagebox.showinfo(
                "成功", 
                f"试卷已成功合并到文件夹: {path}\n\n包含:\n1. 合并后的试卷文档\n2. 答案部分\n3. 相关图片文件"
            ))
            
        except Exception as e:
            error_msg = f"合并失败: {str(e)}"
            print(f"[错误] {error_msg}")
            import traceback
            traceback.print_exc()
            self.root.after(0, lambda msg=error_msg: messagebox.showerror("错误", msg))
        finally:
            self.root.after(0, self._stop_progress)
    
    def run(self):
        """运行GUI"""
        self.root.mainloop()


class MarkdownProcessor:
    """Markdown处理器"""
    
    def parse_markdown(self, file_path: str) -> Tuple[List[Dict], List[str]]:
        """解析markdown文件，返回(questions, answers)"""
        try:
            print(f"[调试] 开始解析文件: {file_path}")
            
            # 尝试多种编码方式读取文件
            content = None
            encodings = ['utf-8', 'utf-8-sig', 'gbk', 'gb2312', 'cp936']
            
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        content = f.read()
                    print(f"[调试] 成功使用编码: {encoding}")
                    break
                except UnicodeDecodeError as e:
                    print(f"[调试] 编码 {encoding} 失败: {str(e)}")
                    continue
            
            if content is None:
                raise Exception(f"无法识别文件编码: {file_path}")
            
            print(f"[调试] 文件内容长度: {len(content)} 字符")
            
            questions = self._extract_questions(content, file_path)
            answers = self._extract_answers_from_questions(questions)
            
            print(f"[调试] 解析完成 - 题目: {len(questions)}, 答案: {len(answers)}")
            
            return questions, answers
            
        except Exception as e:
            print(f"[错误] 解析文件失败: {file_path}")
            print(f"[错误] 详细信息: {str(e)}")
            import traceback
            traceback.print_exc()
            raise Exception(f"解析文件失败 {file_path}: {str(e)}")
    
    def _extract_questions(self, content: str, file_path: str) -> List[Dict]:
        """提取题目"""
        questions = []
        print(f"[调试] 开始提取题目，文件: {os.path.basename(file_path)}")
        
        # 按题号分割 (1\. 2\. 等格式)
        pattern = r'(\d+\\?\\.)'
        parts = re.split(pattern, content)
        print(f"[调试] 按题号分割得到 {len(parts)} 个部分")
        
        base_dir = os.path.dirname(file_path)
        print(f"[调试] 基础目录: {base_dir}")
        
        current_question = None
        question_count = 0
        
        for i, part in enumerate(parts):
            if re.match(r'\d+\\?\\.', part):
                # 这是题号
                if current_question:
                    # 处理前一个题目
                    self._process_question_content(current_question, base_dir)
                    questions.append(current_question)
                    question_count += 1
                
                try:
                    # 清理字符串，移除可能的特殊字符和转义符
                    clean_part = part.replace('.', '').replace('\r', '').replace('\n', '').replace('\\', '').strip()
                    question_num = int(clean_part)
                    print(f"[调试] 找到题目 {question_num}")
                except ValueError:
                    # 如果转换失败，跳过这个部分
                    print(f"[警告] 无法解析题号: {repr(part)}")
                    continue
                    
                current_question = {
                    'number': question_num,
                    'content': '',
                    'answer': '',
                    'images': []
                }
            elif current_question and part.strip():
                # 这是题目内容，需要从中分离题目和答案
                current_question['raw_content'] = part.strip()
        
        # 处理最后一个题目
        if current_question:
            self._process_question_content(current_question, base_dir)
            questions.append(current_question)
            question_count += 1
        
        print(f"[调试] 题目提取完成，共 {len(questions)} 个题目")
        
        return questions[:21]  # 只取前21题
    
    def _process_question_content(self, question: Dict, base_dir: str):
        """处理题目内容，分离题目和答案"""
        raw_content = question.get('raw_content', '')
        
        # 查找【答案】标记
        answer_match = re.search(r'【答案】(.*?)(?=【解析】|【分析】|【详解】|$)', raw_content, re.DOTALL)
        
        if answer_match:
            # 提取答案
            answer = answer_match.group(1).strip()
            question['answer'] = answer
            print(f"[调试] 题目 {question['number']} 答案: {answer}")
            
            # 提取题目内容（从开始到【答案】之前）
            answer_start = raw_content.find('【答案】')
            if answer_start > 0:
                question_content = raw_content[:answer_start].strip()
            else:
                question_content = raw_content
        else:
            # 没有找到答案标记，整个内容作为题目
            question_content = raw_content
            question['answer'] = ''
            print(f"[警告] 题目 {question['number']} 未找到答案")
        
        # 处理题目内容中的图片
        question['content'] = self._process_images_in_content(question_content, base_dir, question['number'])
        
        # 清理raw_content
        if 'raw_content' in question:
            del question['raw_content']
    
    def _process_images_in_content(self, content: str, base_dir: str, question_num: int) -> str:
        """处理内容中的图片引用，保持相对路径"""
        # 提取图片路径
        img_pattern = r'!\[.*?\]\((.*?)\)'
        images = re.findall(img_pattern, content)
        
        processed_content = content
        
        for img in images:
            print(f"[调试] 题目 {question_num} 找到图片引用: {img}")
            if not img.startswith('http'):
                # 验证图片文件是否存在（用于调试），但保持相对路径
                img_exists = False
                
                # 尝试不同的路径组合来验证文件存在性
                possible_paths = [
                    os.path.join(base_dir, img),
                    os.path.join(os.path.dirname(base_dir), img),
                    img if os.path.isabs(img) else None
                ]
                
                for path in possible_paths:
                    if path and os.path.exists(path):
                        img_exists = True
                        print(f"[调试] 图片文件存在: {path}")
                        break
                
                if not img_exists:
                    print(f"[警告] 图片文件可能不存在，但保持原始引用: {img}")
                    print(f"[警告] 尝试的路径:")
                    for path in possible_paths:
                        if path:
                            print(f"  - {path}")
                
                # 保持原始的相对路径引用，不做任何修改
                # 因为图片文件夹会被复制到输出目录，相对路径引用会正确工作
        
        return processed_content
    
    def _extract_answers_from_questions(self, questions: List[Dict]) -> List[str]:
        """从题目中提取答案"""
        answers = []
        for question in questions:
            answers.append(question.get('answer', ''))
        return answers


class PaperMerger:
    """试卷合并器"""
    
    def __init__(self):
        # 区域列表，用于排序
        self.districts = [
            "海淀区", "东城区", "西城区", "朝阳区", "丰台区", "石景山区",
            "门头沟区", "房山区", "通州区", "顺义区", "昌平区", "大兴区",
            "怀柔区", "平谷区", "密云区", "延庆区"
        ]
    
    def merge_papers(self, papers: List[ExamPaper], output_folder: str):
        """合并试卷到指定文件夹"""
        try:
            # 创建输出文件夹
            os.makedirs(output_folder, exist_ok=True)
            print(f"[调试] 创建输出文件夹: {output_folder}")
            
            # 生成合并后的markdown文档
            merged_content = self._generate_merged_content(papers)
            
            # 写入合并后的文档
            merged_file_path = os.path.join(output_folder, "合并试卷.md")
            with open(merged_file_path, 'w', encoding='utf-8') as f:
                f.write(merged_content)
            
            print(f"[调试] 合并文档已保存: {merged_file_path}")
            
            # 复制图片文件夹
            self._copy_image_folders(papers, output_folder)
            
            print(f"[调试] 试卷合并完成")
            
        except Exception as e:
            print(f"[错误] 合并试卷失败: {str(e)}")
            raise
    
    def _generate_merged_content(self, papers: List[ExamPaper]) -> str:
        """生成合并后的内容"""
        content = []
        
        # 添加标题
        content.append("# 试卷合集\n\n")
        content.append(f"*生成时间: {datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')}*\n\n")
        
        # 按年份和考试类型对试卷进行分组
        # 首先按年份分组
        papers_by_year = {}
        for paper in papers:
            if not paper.questions:
                continue
                
            if paper.year not in papers_by_year:
                papers_by_year[paper.year] = []
            papers_by_year[paper.year].append(paper)
        
        # 按年份从新到旧排序
        sorted_years = sorted(papers_by_year.keys(), reverse=True)
        
        # 遍历每个年份
        for year in sorted_years:
            content.append(f"# {year}年试卷\n\n")
            
            # 按考试类型分组
            papers_by_exam_type = {}
            for paper in papers_by_year[year]:
                if paper.exam_type not in papers_by_exam_type:
                    papers_by_exam_type[paper.exam_type] = []
                papers_by_exam_type[paper.exam_type].append(paper)
            
            # 按考试类型顺序排序：上学期期末、一模、二模
            exam_type_order = {"上学期期末": 1, "一模": 2, "二模": 3}
            sorted_exam_types = sorted(papers_by_exam_type.keys(), key=lambda x: exam_type_order.get(x, 99))
            
            # 遍历每个考试类型
            for exam_type in sorted_exam_types:
                content.append(f"## {exam_type}\n\n")
                
                # 按区域排序
                sorted_papers = sorted(papers_by_exam_type[exam_type], key=lambda p: self.districts.index(p.district) if p.district in self.districts else 99)
                
                # 生成每套试卷的内容
                for paper in sorted_papers:
                    print(f"[调试] 生成试卷内容: {paper.display_name}")
                    
                    # 试卷标题
                    content.append(f"### {paper.district}\n\n")
                    
                    # 选择题 (1-10题)
                    if len(paper.questions) >= 10:
                        content.append("#### 一、选择题\n\n")
                        for i in range(10):
                            if i < len(paper.questions):
                                question = paper.questions[i]
                                content.append(f"{question['number']}. {question['content']}\n\n")
                        
                        # 检查是否需要分页（前10题占3页中的一部分）
                        content.append("---\n\n")  # 分页符
                    
                    # 填空题 (11-15题)
                    if len(paper.questions) >= 15:
                        content.append("#### 二、填空题\n\n")
                        for i in range(10, 15):
                            if i < len(paper.questions):
                                question = paper.questions[i]
                                content.append(f"{question['number']}. {question['content']}\n\n")
                        
                        content.append("---\n\n")  # 分页符
                    
                    # 解答题 (16-19题，占两页)
                    if len(paper.questions) >= 19:
                        content.append("#### 三、解答题\n\n")
                        for i in range(15, 19):
                            if i < len(paper.questions):
                                question = paper.questions[i]
                                content.append(f"{question['number']}. {question['content']}\n\n")
                        
                        content.append("---\n\n")  # 分页符
                    
                    # 重点题目 (20-21题，占一页)
                    if len(paper.questions) >= 21:
                        # 20题放在页面顶部
                        if 19 < len(paper.questions):
                            question = paper.questions[19]
                            content.append(f"{question['number']}. {question['content']}\n\n")
                        
                        # 添加空白
                        content.append("\n\n\n")
                        
                        # 21题放在页面底部
                        if 20 < len(paper.questions):
                            question = paper.questions[20]
                            content.append(f"{question['number']}. {question['content']}\n\n")
                        
                        content.append("---\n\n")  # 分页符
        
        # 生成答案部分
        content.append("# 答案部分\n\n")
        
        # 同样按年份和考试类型组织答案
        for year in sorted_years:
            content.append(f"## {year}年答案\n\n")
            
            # 按考试类型分组
            papers_by_exam_type = {}
            for paper in papers_by_year[year]:
                if not paper.answers:
                    continue
                    
                if paper.exam_type not in papers_by_exam_type:
                    papers_by_exam_type[paper.exam_type] = []
                papers_by_exam_type[paper.exam_type].append(paper)
            
            # 按考试类型顺序排序
            sorted_exam_types = sorted(papers_by_exam_type.keys(), key=lambda x: exam_type_order.get(x, 99))
            
            # 遍历每个考试类型
            for exam_type in sorted_exam_types:
                content.append(f"### {exam_type}答案\n\n")
                
                # 按区域排序
                sorted_papers = sorted(papers_by_exam_type[exam_type], key=lambda p: self.districts.index(p.district) if p.district in self.districts else 99)
                
                # 生成每套试卷的答案
                for paper in sorted_papers:
                    content.append(f"#### {paper.district} - 答案\n\n")
                    
                    # 选择题答案表格 (1-10题)
                    if len(paper.answers) >= 10:
                        content.append("##### 选择题答案\n\n")
                        content.append("| 题号 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |\n")
                        content.append("|------|---|---|---|---|---|---|---|---|---|----|\n")
                        content.append("| 答案 |")
                        for i in range(10):
                            if i < len(paper.answers):
                                content.append(f" {paper.answers[i]} |")
                            else:
                                content.append(" |")
                        content.append("\n\n")
                    
                    # 填空题答案 (11-15题)
                    if len(paper.answers) >= 15:
                        content.append("##### 填空题答案\n\n")
                        for i in range(10, 15):
                            if i < len(paper.answers):
                                content.append(f"{i+1}. {paper.answers[i]}  ")
                        content.append("\n\n")
                    
                    # 解答题答案 (16-21题)
                    if len(paper.answers) >= 21:
                        content.append("##### 解答题答案\n\n")
                        for i in range(15, 21):
                            if i < len(paper.answers):
                                content.append(f"{i+1}. {paper.answers[i]}\n\n")
                    
                    content.append("---\n\n")  # 分页符
        
        return ''.join(content)
    
    def _copy_image_folders(self, papers: List[ExamPaper], output_folder: str):
        """复制图片文件夹"""
        try:
            print(f"[调试] 开始复制图片文件夹")
            copied_folders = set()  # 避免重复复制
            
            for paper in papers:
                if not paper.file_path:
                    continue
                    
                # 获取原始文件的目录
                source_dir = os.path.dirname(paper.file_path)
                
                # 查找对应的图片文件夹，尝试多种命名方式
                md_filename = os.path.basename(paper.file_path)
                base_name = md_filename.replace('.md', '')
                
                # 可能的图片文件夹名称
                possible_image_folders = [
                    f"{base_name}_images",
                    f"{base_name} _images",  # 有空格的情况
                    f"{base_name}_images",
                    "images",
                    "_images"
                ]
                
                source_image_folder = None
                image_folder_name = None
                
                # 查找存在的图片文件夹
                for folder_name in possible_image_folders:
                    test_path = os.path.join(source_dir, folder_name)
                    if os.path.exists(test_path) and os.path.isdir(test_path):
                        source_image_folder = test_path
                        image_folder_name = folder_name
                        break
                
                if source_image_folder and source_image_folder not in copied_folders:
                    # 目标图片文件夹路径
                    target_image_folder = os.path.join(output_folder, image_folder_name)
                    
                    try:
                        # 如果目标文件夹已存在，先删除
                        if os.path.exists(target_image_folder):
                            shutil.rmtree(target_image_folder)
                        
                        # 复制整个图片文件夹
                        shutil.copytree(source_image_folder, target_image_folder)
                        copied_folders.add(source_image_folder)
                        
                        print(f"[调试] 复制图片文件夹: {source_image_folder} -> {target_image_folder}")
                        
                        # 统计复制的图片数量
                        image_count = len([f for f in os.listdir(target_image_folder) 
                                         if f.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.svg'))])
                        print(f"[调试] 复制了 {image_count} 个图片文件")
                        
                    except Exception as e:
                        print(f"[错误] 复制图片文件夹失败 {source_image_folder}: {str(e)}")
                        continue
                        
                else:
                    if not source_image_folder:
                        print(f"[警告] 未找到图片文件夹，尝试的路径:")
                        for folder_name in possible_image_folders:
                            test_path = os.path.join(source_dir, folder_name)
                            print(f"  - {test_path}")
                    else:
                        print(f"[信息] 图片文件夹已复制过: {source_image_folder}")
            
            print(f"[调试] 图片文件夹复制完成，共复制了 {len(copied_folders)} 个文件夹")
            
        except Exception as e:
            print(f"[错误] 复制图片文件夹过程失败: {str(e)}")
            import traceback
            traceback.print_exc()
            # 不抛出异常，因为图片复制失败不应该影响主要功能


if __name__ == "__main__":
    try:
        app = ExamClassifierNewGUI()
        app.run()
    except Exception as e:
        print(f"程序启动失败: {str(e)}")
        import traceback
        traceback.print_exc()
        input("按回车键退出...")
