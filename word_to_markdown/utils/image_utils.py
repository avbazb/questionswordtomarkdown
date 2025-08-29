import os
import subprocess
import tempfile
import winreg
from PIL import Image
from concurrent.futures import ThreadPoolExecutor, as_completed

# 缓存ImageMagick可执行路径，避免重复查找
_MAGICK_CMD_CACHE = None

def _get_imagemagick_cached():
    global _MAGICK_CMD_CACHE
    if _MAGICK_CMD_CACHE:
        return _MAGICK_CMD_CACHE
    cmd = _find_imagemagick()
    _MAGICK_CMD_CACHE = cmd
    return cmd

# ---------------- 新增：图像哈希与匹配辅助 ---------------- #



def hamming_distance(a: int, b: int) -> int:
    """计算两个整数表示的哈希的汉明距离"""
    return (a ^ b).bit_count()

def rasterize_to_png_for_hash(src_path: str) -> str | None:
    """
    将图片统一为PNG用于hash计算。
    - 位图格式（png/jpg/jpeg）直接返回原路径
    - 矢量/WMF/SVG 通过ImageMagick栅格化为临时PNG
    返回PNG路径；失败返回None
    """
    ext = os.path.splitext(src_path)[1].lower()
    if ext in ['.png', '.jpg', '.jpeg']:
        return src_path
    
    # 对于SVG文件，如果没有ImageMagick则直接跳过
    if ext == '.svg':
        magick_cmd = _find_imagemagick()
        if not magick_cmd:
            print(f"跳过SVG文件哈希计算（无ImageMagick）: {os.path.basename(src_path)}")
            return None
    
    magick_cmd = _find_imagemagick()
    if not magick_cmd:
        return None
    fd, tmp_png = tempfile.mkstemp(suffix='.png')
    os.close(fd)
    try:
        cmd = [
            magick_cmd,
            src_path,
            '-density', '300',
            '-background', 'white',
            '-alpha', 'remove',
            '-alpha', 'off',
            tmp_png
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode != 0 or (not os.path.exists(tmp_png)):
            print(f"ImageMagick转换失败: {os.path.basename(src_path)} -> {result.stderr if result.stderr else '未知错误'}")
            try:
                if os.path.exists(tmp_png):
                    os.remove(tmp_png)
            finally:
                return None
        return tmp_png
    except Exception as e:
        print(f"图片栅格化异常: {os.path.basename(src_path)} - {e}")
        try:
            if os.path.exists(tmp_png):
                os.remove(tmp_png)
        finally:
            return None

def compute_image_hash(image_path: str, hash_size: int = 8):
    """
    计算图片的感知哈希值，用于图片相似性比较（带超时保护）
    
    Args:
        image_path: 图片文件路径
        hash_size: 哈希大小，默认8x8=64位
        
    Returns:
        tuple: (hash_value, width, height, temp_file_to_cleanup) 或 (0, 0, 0, None) 如果失败
    """
    from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
    
    def _compute_hash_internal():
        return _compute_image_hash_internal(image_path, hash_size)
    
    try:
        # 使用线程池提供超时保护
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_compute_hash_internal)
            return future.result(timeout=10.0)  # 10秒超时
    except FuturesTimeoutError:
        print(f"图片哈希计算超时: {os.path.basename(image_path)}")
        return 0, 0, 0, None
    except Exception as e:
        print(f"图片哈希计算出错: {os.path.basename(image_path)} - {e}")
        return 0, 0, 0, None

def _compute_image_hash_internal(image_path: str, hash_size: int = 8):
    """
    内部图片哈希计算函数
    """
    if not os.path.exists(image_path):
        return 0, 0, 0, None
    
    temp_file_to_cleanup = None
    try:
        # 先尝试栅格化为PNG（用于矢量图像）
        png_path = rasterize_to_png_for_hash(image_path)
        if png_path and png_path != image_path:
            temp_file_to_cleanup = png_path
            actual_path = png_path
        else:
            actual_path = image_path
        
        if not os.path.exists(actual_path):
            return 0, 0, 0, temp_file_to_cleanup
        
        # 检查文件大小，避免处理过大的文件
        file_size = os.path.getsize(actual_path)
        if file_size > 50 * 1024 * 1024:  # 50MB限制
            print(f"图片文件过大，跳过哈希计算: {os.path.basename(image_path)} ({file_size/1024/1024:.1f}MB)")
            return 0, 0, 0, temp_file_to_cleanup
        
        # 使用PIL打开图像
        try:
            with Image.open(actual_path) as img:
                # 设置图片解码限制，防止恶意图片攻击
                Image.MAX_IMAGE_PIXELS = 100000000  # 100MP限制
                
                # 获取原始尺寸
                original_width, original_height = img.size
                
                # 如果图片过大，先缩小再计算哈希
                if original_width * original_height > 10000000:  # 10MP
                    max_size = 2000
                    ratio = min(max_size / original_width, max_size / original_height)
                    new_size = (int(original_width * ratio), int(original_height * ratio))
                    img = img.resize(new_size, Image.Resampling.LANCZOS)
                
                # 转换为灰度图像
                if img.mode != 'L':
                    img = img.convert('L')
                
                # 计算平均哈希
                hash_value = _average_hash_from_image(img, hash_size)
                
                return hash_value, original_width, original_height, temp_file_to_cleanup
        except Exception as e:
            print(f"PIL处理图片出错: {os.path.basename(image_path)} - {e}")
            return 0, 0, 0, temp_file_to_cleanup
    
    except Exception as e:
        print(f"图片哈希计算异常: {os.path.basename(image_path)} - {e}")
        return 0, 0, 0, temp_file_to_cleanup
    finally:
        # 清理临时文件
        if temp_file_to_cleanup and os.path.exists(temp_file_to_cleanup):
            try:
                os.remove(temp_file_to_cleanup)
            except:
                pass

def _average_hash_from_image(img, hash_size=8):
    """
    从PIL图像对象计算平均哈希
    """
    try:
        # 缩放到hash_size x hash_size
        img = img.resize((hash_size, hash_size), Image.Resampling.LANCZOS)
        
        # 转换为numpy数组
        import numpy as np
        pixels = np.array(img)
        
        # 计算平均值
        avg = pixels.mean()
        
        # 生成哈希
        hash_value = 0
        for i, pixel in enumerate(pixels.flatten()):
            if pixel > avg:
                hash_value |= (1 << i)
        
        return hash_value
    except Exception as e:
        print(f"计算平均哈希出错: {e}")
        return 0

# ---------------- 现有功能 ---------------- #

def detect_formula(image):
    """
    检测图片是否为数学公式
    
    Args:
        image: PIL Image对象
    
    Returns:
        bool: 如果是公式返回True，否则返回False
    """
    try:
        if not image:
            return False
            
        width, height = image.size
        if height == 0 or width == 0:
            return False
        
        aspect_ratio = width / height
        
        # 公式通常比较细长或者比较方正，排除过于极端的比例
        if aspect_ratio < 0.1 or aspect_ratio > 20:
            return False
        
        # 转换为灰度图
        gray_img = image.convert('L')
        pixels = list(gray_img.getdata())
        if not pixels:
            return False

        # 计算黑色像素比例（文字/公式通常有较多黑色像素）
        black_pixels = sum(1 for p in pixels if p < 200)
        black_ratio = black_pixels / len(pixels)
        
        # 公式通常有适中的黑色像素比例
        if 0.05 < black_ratio < 0.7:
            return True
            
        return False
        
    except Exception as e:
        print(f"公式检测出错: {e}")
        return False

def save_image(image, output_path, format='PNG', optimize_for_text=False):
    """
    保存图片到指定路径
    
    Args:
        image: PIL Image对象
        output_path: 输出路径
        format: 图片格式，默认PNG
        optimize_for_text: 是否为文本优化
    """
    try:
        if format.upper() == 'PNG':
            image.save(output_path, 'PNG', optimize=True)
        elif format.upper() in ['JPEG', 'JPG']:
            # 转换为RGB模式（JPEG不支持透明度）
            if image.mode in ('RGBA', 'LA', 'P'):
                background = Image.new('RGB', image.size, (255, 255, 255))
                if image.mode == 'P':
                    image = image.convert('RGBA')
                background.paste(image, mask=image.split()[-1] if image.mode in ('RGBA', 'LA') else None)
                image = background
            image.save(output_path, 'JPEG', quality=95, optimize=True)
        else:
            image.save(output_path, format)
        return True
    except Exception as e:
        print(f"保存图片失败: {e}")
        return False

def resize_image_keep_ratio(image, max_width=800, max_height=600, output_path=None, optimize_for_text=False):
    """
    按比例缩放图片
    
    Args:
        image: PIL Image对象或图片路径
        max_width: 最大宽度
        max_height: 最大高度
        output_path: 输出路径，如果为None则返回Image对象
        optimize_for_text: 是否为文本优化
    
    Returns:
        PIL Image对象或保存成功的布尔值
    """
    try:
        if isinstance(image, str):
            image = Image.open(image)
        
        # 如果图片尺寸已经小于限制，直接返回
        if image.width <= max_width and image.height <= max_height:
            if output_path:
                return save_image(image, output_path, optimize_for_text=optimize_for_text)
            return image
        
        # 计算缩放比例
        width_ratio = max_width / image.width
        height_ratio = max_height / image.height
        ratio = min(width_ratio, height_ratio)
        
        # 计算新尺寸
        new_width = int(image.width * ratio)
        new_height = int(image.height * ratio)
        
        # 缩放图片
        resized_image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        if output_path:
            return save_image(resized_image, output_path, optimize_for_text=optimize_for_text)
        return resized_image
        
    except Exception as e:
        print(f"缩放图片失败: {e}")
        return False if output_path else None

def _find_imagemagick():
    """
    查找ImageMagick的magick.exe可执行文件
    
    Returns:
        str: magick.exe的完整路径，如果未找到返回None
    """
    # 首先检查PATH环境变量
    try:
        result = subprocess.run(['magick', '-version'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0 and 'ImageMagick' in result.stdout:
            return 'magick'
    except (subprocess.TimeoutExpired, FileNotFoundError, subprocess.SubprocessError):
        print("在PATH中未找到ImageMagick，尝试其他方法...")
    
    # 检查Windows注册表
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\ImageMagick\Current") as key:
            install_path = winreg.QueryValueEx(key, "BinPath")[0]
            magick_path = os.path.join(install_path, "magick.exe")
            if os.path.exists(magick_path):
                # 验证这确实是ImageMagick
                result = subprocess.run([magick_path, '-version'], capture_output=True, text=True, timeout=5)
                if result.returncode == 0 and 'ImageMagick' in result.stdout:
                    print(f"从注册表找到ImageMagick: {magick_path}")
                    return magick_path
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired, subprocess.SubprocessError):
        pass
    
    # 检查常见安装路径
    common_paths = [
        r"C:\Program Files\ImageMagick-*\magick.exe",
        r"C:\Program Files (x86)\ImageMagick-*\magick.exe",
        r"C:\ImageMagick\magick.exe"
    ]
    
    import glob
    for path_pattern in common_paths:
        for path in glob.glob(path_pattern):
            if os.path.exists(path):
                try:
                    result = subprocess.run([path, '-version'], capture_output=True, text=True, timeout=5)
                    if result.returncode == 0 and 'ImageMagick' in result.stdout:
                        print(f"在常见路径找到ImageMagick: {path}")
                        return path
                except (subprocess.TimeoutExpired, subprocess.SubprocessError):
                    continue
    
    return None

def convert_wmf_to_svg(wmf_path, svg_path, magick_cmd: str | None = None):
    """
    将WMF文件转换为SVG格式，并缩小24倍
    
    Args:
        wmf_path: 输入WMF文件路径
        svg_path: 输出SVG文件路径
    
    Returns:
        bool: 转换是否成功
    """
    try:
        # 查找ImageMagick（带缓存）
        magick_cmd = magick_cmd or _get_imagemagick_cached()
        if not magick_cmd:
            print("ImageMagick未安装，无法转换WMF为SVG")
            return False
        
        # 构建转换命令，添加缩放参数
        cmd = [
            magick_cmd, 
            wmf_path,
            '-resize', '4.17%',  # 1/24 ≈ 4.17%
            '-density', '300',   # 保持高质量
            svg_path
        ]
        
        print(f"正在转换WMF为SVG (缩小24倍): {os.path.basename(wmf_path)} -> {os.path.basename(svg_path)}")
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        
        if result.returncode == 0:
            print(f"WMF转SVG成功: {os.path.basename(svg_path)}")
            return True
        else:
            print(f"WMF转SVG失败 (返回码: {result.returncode})")
            print(f"错误输出: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        print("WMF转SVG超时")
        return False
    except Exception as e:
        print(f"WMF转SVG时出错: {str(e)}")
        return False

def batch_convert_wmf_to_svg(directory, max_workers: int | None = None):
    """
    批量将目录中的WMF文件转换为SVG
    
    Args:
        directory: 包含WMF文件的目录路径
    
    Returns:
        tuple: (成功数量, 总数量)
    """
    if not os.path.exists(directory):
        print(f"目录不存在: {directory}")
        return 0, 0
    
    wmf_files = [f for f in os.listdir(directory) if f.lower().endswith('.wmf')]
    
    if not wmf_files:
        print(f"目录中没有WMF文件: {directory}")
        return 0, 0
    
    success_count = 0
    skipped_fresh = 0
    total_count = len(wmf_files)

    magick_cmd = _get_imagemagick_cached()
    if not magick_cmd:
        print("未找到ImageMagick，无法并发转换WMF→SVG")
        return 0, total_count

    # 并发度：默认不超过4或CPU核心数
    if max_workers is None:
        try:
            cpu_cnt = os.cpu_count() or 1
        except Exception:
            cpu_cnt = 1
        max_workers = min(4, max(1, cpu_cnt))

    print(f"开始并发转换WMF为SVG，共 {total_count} 个文件，max_workers={max_workers}")

    def submit_or_skip(wmf_file: str):
        wmf_path = os.path.join(directory, wmf_file)
        svg_file = wmf_file.rsplit('.', 1)[0] + '.svg'
        svg_path = os.path.join(directory, svg_file)
        # 若已存在且更新，无需重复转换
        if os.path.exists(svg_path):
            try:
                if os.path.getmtime(svg_path) >= os.path.getmtime(wmf_path) and os.path.getsize(svg_path) > 0:
                    return ('skip', wmf_file)
            except Exception:
                pass
        ok = convert_wmf_to_svg(wmf_path, svg_path, magick_cmd=magick_cmd)
        return ('ok' if ok else 'fail', wmf_file)

    futures = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for wf in wmf_files:
            futures.append(executor.submit(submit_or_skip, wf))
        for idx, fut in enumerate(as_completed(futures), start=1):
            try:
                status, name = fut.result()
                if status == 'ok':
                    success_count += 1
                elif status == 'skip':
                    skipped_fresh += 1
            except Exception as e:
                print(f"并发转换任务异常: {e}")
            if idx % 10 == 0 or idx == total_count:
                print(f"WMF→SVG 进度: {idx}/{total_count} (成功:{success_count}, 跳过:{skipped_fresh})")

    print(f"WMF转SVG完成：成功 {success_count}，跳过 {skipped_fresh}，总计 {total_count}")
    return success_count, total_count 