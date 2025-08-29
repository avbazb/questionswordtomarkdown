#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import sys
from converters.word_converter import WordConverter
from converters.pdf_converter import PDFConverter
from concurrent.futures import ThreadPoolExecutor, \
 TimeoutError as FuturesTimeoutError
import threading
import queue
import time

class ConverterManager:
	"""
	转换管理器，负责管理文档转换过程
	"""
	def __init__(self):
		self.word_app = None
		self._word_thread = None
		self._word_queue = None
		self._result_queue = None
	
	def __enter__(self):
		"""进入上下文管理器"""
		# 创建专用的Word线程来处理COM对象
		self._word_queue = queue.Queue()
		self._result_queue = queue.Queue()
		self._word_thread = threading.Thread(target=self._word_worker, daemon=True)
		self._word_thread.start()
		
		# 等待Word应用初始化完成
		self._word_queue.put(('init', None, None))
		result = self._result_queue.get(timeout=30)  # 30秒初始化超时
		if not result:
			raise RuntimeError("Word应用初始化失败")
		
		return self

	def __exit__(self, exc_type, exc_val, exc_tb):
		"""退出上下文管理器"""
		# 通知Word线程退出
		if self._word_queue:
			self._word_queue.put(('quit', None, None))
			try:
				self._result_queue.get(timeout=10)  # 等待清理完成
			except:
				pass
		
		# 等待线程结束
		if self._word_thread and self._word_thread.is_alive():
			self._word_thread.join(timeout=5)
	
	def _word_worker(self):
		"""Word工作线程，处理所有COM操作"""
		import pythoncom
		import win32com.client
		
		word_app = None
		try:
			pythoncom.CoInitialize()
			
			while True:
				try:
					command, input_path, output_path = self._word_queue.get(timeout=1)
					
					if command == 'init':
						try:
							word_app = win32com.client.Dispatch("Word.Application")
							word_app.Visible = False
							self._result_queue.put(True)
						except Exception as e:
							print(f"Word初始化失败: {e}")
							self._result_queue.put(False)
					
					elif command == 'convert':
						try:
							converter = WordConverter()
							result = converter.convert(word_app, input_path, output_path)
							self._result_queue.put(result)
						except Exception as e:
							print(f"Word转换出错: {e}")
							self._result_queue.put(False)
					
					elif command == 'quit':
						break
						
				except queue.Empty:
					continue
				except Exception as e:
					print(f"Word工作线程出错: {e}")
					self._result_queue.put(False)
		
		finally:
			# 清理资源
			if word_app:
				try:
					word_app.Quit()
				except:
					pass
			try:
				pythoncom.CoUninitialize()
			except:
				pass
			self._result_queue.put(True)  # 通知清理完成
	
	def convert_file(self, input_path, output_path, per_file_timeout_seconds: float = 600.0):
		"""
		转换文件
		
		Args:
			input_path: 输入文件路径
			output_path: 输出文件路径
			per_file_timeout_seconds: 单文件超时时间（秒）
			
		Returns:
			bool: 转换是否成功
		"""
		output_dir = os.path.dirname(output_path)
		if output_dir and not os.path.exists(output_dir):
			os.makedirs(output_dir, exist_ok=True)
		
		ext = os.path.splitext(input_path)[1].lower()
		
		if ext in ['.doc', '.docx']:
			try:
				# 通过专用线程处理Word转换，带超时保护
				self._word_queue.put(('convert', input_path, output_path))
				result = self._result_queue.get(timeout=per_file_timeout_seconds)
				return result
			except queue.Empty:
				# 超时处理
				skipped_log = output_path + ".skipped.txt"
				with open(skipped_log, "a", encoding="utf-8") as sf:
					sf.write(f"超时跳过: {os.path.basename(input_path)} (>{per_file_timeout_seconds}s)\n")
				print(f"Word转换超时: {os.path.basename(input_path)} (>{per_file_timeout_seconds}s)")
				return False
			except Exception as e:
				skipped_log = output_path + ".skipped.txt"
				with open(skipped_log, "a", encoding="utf-8") as sf:
					sf.write(f"出错跳过: {os.path.basename(input_path)} - {e}\n")
				print(f"出错跳过文件: {os.path.basename(input_path)} - {e}")
				return False
		
		# 非 Word（如 PDF）可使用线程池以提供超时保护
		if ext == '.pdf':
			def do_pdf():
				return PDFConverter().convert(input_path, output_path)
			try:
				with ThreadPoolExecutor(max_workers=1) as executor:
					fut = executor.submit(do_pdf)
					return fut.result(timeout=per_file_timeout_seconds)
			except FuturesTimeoutError:
				skipped_log = output_path + ".skipped.txt"
				with open(skipped_log, "a", encoding="utf-8") as sf:
					sf.write(f"超时跳过: {os.path.basename(input_path)} (>{per_file_timeout_seconds}s)\n")
				print(f"超时跳过文件: {os.path.basename(input_path)} (>{per_file_timeout_seconds}s)")
				return False
			except Exception as e:
				skipped_log = output_path + ".skipped.txt"
				with open(skipped_log, "a", encoding="utf-8") as sf:
					sf.write(f"出错跳过: {os.path.basename(input_path)} - {e}\n")
				print(f"出错跳过文件: {os.path.basename(input_path)} - {e}")
				return False
		
		# 其他类型暂不支持
		return False
	
	def get_supported_extensions(self):
		"""
		获取支持的文件扩展名列表
		
		Returns:
			list: 支持的文件扩展名列表
		"""
		return ['.docx', '.doc', '.pdf'] 