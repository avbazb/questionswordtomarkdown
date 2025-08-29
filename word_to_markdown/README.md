# Office文档转Markdown工具

一个功能强大的Python工具，用于将Word文档（.docx, .doc）和PDF文件批量转换为Markdown格式。

## 功能特性

- 🔄 **批量转换**: 递归扫描文件夹，处理所有Word和PDF文档
- 📊 **表格支持**: 完整保留表格结构，转换为Markdown表格格式
- 🧮 **公式处理**: 自动识别并提取MathType和Word公式，保存为图片
- 🖼️ **图片处理**: 智能处理文档中的图片，支持多种格式
- 📐 **WMF格式**: 公式图片可保存为WMF矢量格式（需要ImageMagick）
- 🎨 **美观界面**: 基于PyQt6的现代化用户界面
- ⚡ **实时进度**: 转换过程实时显示进度和状态
- 🔧 **稳定性**: 优化的COM对象管理，确保转换过程稳定

## 系统要求

- Python 3.8+
- Windows 10/11
- Microsoft Office（用于Word文档转换）
- ImageMagick（可选，用于WMF格式支持）

## 依赖包

```
python-docx==0.8.11
PyMuPDF==1.23.14
PyQt6==6.6.1
python-markdown==3.5.1
pywin32==306
pillow==10.1.0
beautifulsoup4==4.12.2
html2text==2020.1.16
numpy==1.24.3
```

## 安装指南

### 1. 安装Python依赖

```bash
pip install -r requirements.txt
```

### 2. 安装ImageMagick（可选，用于WMF格式支持）

**方法一：使用Chocolatey（推荐）**
```bash
# 首先安装Chocolatey（如果未安装）
# 在管理员权限的PowerShell中运行：
Set-ExecutionPolicy Bypass -Scope Process -Force; [System.Net.ServicePointManager]::SecurityProtocol = [System.Net.ServicePointManager]::SecurityProtocol -bor 3072; iex ((New-Object System.Net.WebClient).DownloadString('https://community.chocolatey.org/install.ps1'))

# 然后安装ImageMagick
choco install imagemagick
```

**方法二：手动下载安装**
1. 访问 [ImageMagick官网](https://imagemagick.org/script/download.php#windows)
2. 下载适合您系统的安装包
3. 运行安装程序，确保勾选"Install development headers and libraries for C and C++"
4. 安装完成后，重启命令行工具

**验证安装**
```bash
magick -version
```

## 使用方法

### 图形界面模式
```bash
py main.py
```

### 批处理模式
```bash
start.bat
```

## 图片格式说明

- **公式图片**: 默认保存为WMF矢量格式（如果ImageMagick可用），否则保存为高质量PNG
- **普通图片**: 保存为PNG格式，自动调整大小（最大800x600像素）
- **图片优化**: 公式图片使用文字优化参数，确保清晰度

## 项目结构

```
pdf to markdown office/
├── main.py                 # 程序入口
├── start.bat              # 启动脚本
├── requirements.txt       # 依赖包列表
├── README.md             # 项目说明
├── ui/                   # 用户界面模块
│   ├── main_window.py    # 主窗口
│   ├── custom_widgets.py # 自定义控件
│   ├── icons.py         # 图标资源
│   └── style.qss        # 样式表
├── converters/           # 转换器模块
│   ├── converter_manager.py  # 转换管理器
│   ├── word_converter.py     # Word转换器
│   └── pdf_converter.py      # PDF转换器
└── utils/               # 工具函数
    ├── image_utils.py   # 图片处理工具
    └── markdown_utils.py # Markdown工具
```

## 转换原理

### Word文档转换
1. 使用COM API将Word文档导出为HTML
2. 解析HTML内容，提取文本、表格和图片
3. 识别公式图片并优化保存
4. 转换为Markdown格式

### PDF文档转换
1. 使用PyMuPDF提取文本和图片
2. 启发式识别公式区域
3. 处理表格和列表结构
4. 生成Markdown内容

## 常见问题

**Q: 转换时出现"成功一个，失败一个"的问题？**
A: 这个问题已经通过优化COM对象生命周期管理得到解决。现在程序使用单一Word实例处理所有文档。

**Q: 中文字符显示乱码？**
A: 程序会自动检测HTML编码，支持GB2312、GBK等中文编码格式。

**Q: 公式图片太大或不清晰？**
A: 程序会自动识别公式并按原始尺寸保存，使用高DPI确保清晰度。

**Q: 没有ImageMagick，WMF格式无法使用？**
A: 程序会自动降级到PNG格式，不影响正常使用。建议安装ImageMagick以获得更好的公式显示效果。

## 更新日志

- v1.3.0: 添加WMF格式支持，优化公式图片处理
- v1.2.0: 修复COM对象生命周期管理问题
- v1.1.0: 改进中文编码处理，优化公式识别
- v1.0.0: 基础版本发布

## 许可证

本项目基于MIT许可证开源。 