# 素材与数据来源

| 项目 | 来源和使用位置 |
| --- | --- |
| PaperDesk 程序与 PDF 文件图标 | 项目早期使用 AI 辅助绘制。母版为 `assets/paperdesk.svg` 和 `assets/paperdesk-pdf.svg`，`assets` 内的相应 PNG/ICO 用于 Windows 程序、窗口和文件类型。图标构建见 [assets/README.md](../assets/README.md)。 |
| 滚动条箭头和工具栏线图标 | 项目界面资源，见 `assets/scrollbars` 和 `source/ribbon_icons.py`。 |
| 公式字体 | STIX Two Math 2.11 b159 来源为 Ziamath 0.13，采用 SIL OFL 1.1。DejaVu Sans 2.37 来源为 Ziafont 0.11，沿用 Bitstream Vera 与 DejaVu 条款。[字体原始许可](../assets/formula/) |
| 公式脚本 | 本地 MathML 和 UnicodeMath 转换使用两个已编译 JavaScript 文件。MathML-to-LaTeX 1.8.0 包含其锁定的 `@xmldom/xmldom` 0.9.10。源码、重建命令和 MIT 原始条款随公式资源提供。[公式资源说明](../assets/formula/README.md) |
| OCR | Windows OCR 由 Windows 提供。可选 Xiaomi-OCR-0 的项目文件限于适配器、运行接口及部署文档。模型、权重和 PyTorch 由用户按各上游条款获取。[本地 OCR 部署及上游链接](../ocr-runtime/README.md) |

提交界面截图时，请使用合成示例，并检查画面和图片元数据中是否含有个人信息。
