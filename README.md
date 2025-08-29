# 项目简介
这个是一个将某科网、某优网等平台下载的docx/pdf等程序转为markdown文件以实现二次脚本处理的组合方案，解决了在传统上word中公式/图片使用脚本提取、编辑困难等问题。
# 使用方法
## 流程
### word转markdown
前提条件
- Python 3.8+
- Windows 10/11
- Microsoft Office（用于Word文档转换）
- ImageMagick（可选，用于WMF格式支持）

安装Python依赖后，运行word_to_markdown\main.py开始转换

其他详细操作请见[README.md](word_to_markdown\README.md)
### wmf转svg
在转换完成后，程序中默认是wmf格式的图片（png等格式对于公式图片放大之后不友好），其对于常见的markdown编辑软件并不友好，所以我们需要将wmf格式的图片转为svg

前提条件

程序会自动检测以下路径中的工具：

**ImageMagick：**
```
tools/imagemagick/ImageMagick-7.1.2-1-portable-Q16-x64/magick.exe
tools/ImageMagick-7.1.2-1-portable-Q16-x64/magick.exe
```

**Potrace：**
```
tools/potrace-1.16.win64/potrace.exe
tools/potrace/potrace.exe
```

如果自动检测失败，可以手动下载：
- [ImageMagick 便携版](https://imagemagick.org/script/download.php#windows)
- [Potrace Windows 版](https://potrace.sourceforge.net/)

安装完依赖后，运行wmf_to_svg\wmf_to_svg_converter_gpu_accelerated.py（需要有显卡，支持gpu加速）或者wmf_to_svg\wmf_to_svg_converter_multithread.py（cpu版本）进行转换

其他详细操作请见[README.md](wmf_to_svg\README_程序使用说明.md)

### 图片缩小
在转换完成之后，图片分辨率会过大（正常的8-10倍），这个应该是第二个程序的bug，但是懒得改了，所以有了第三个程序

安装完依赖后，运行chang_image\svg_png_scaler.py

其他详细操作请见[README.md](chang_image\SVG_PNG缩放工具使用说明.md)
### 后续处理
参照exam_classifier_new.py

## 结语
Q&A

Q:为什么不将这么多的程序整合到一起，而是要分开放

A:做的时候也没想太多，都是遇到啥问题弄一个程序，最后懒得整合到一块了（整合了也没人看），需要的自己慢慢研究或者提交issues留下联系方式可代做

Q:是AI写的吗

A:是的，但能用就行了[旺柴]