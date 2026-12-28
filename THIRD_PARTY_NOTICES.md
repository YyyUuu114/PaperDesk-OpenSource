# PaperDesk 第三方组件与许可说明

PaperDesk 源代码采用 **GNU Affero General Public License version 3（AGPL-3.0）**。对应源代码位于源码仓库和配套源码包的 `source` 目录；便携运行包的同一发行页面同时提供对应版本的独立源码包。其作者代码按该许可提供，不附带担保。第三方组件仍遵循各自原有许可。完整 GNU 许可文本及已安装包的原始声明见 `licenses`。

本说明依据固定依赖、包元数据、原始许可文件和已检查的 Windows x64 运行包。表内版本用于记录本项目采用的上游组件版本，最终交付件的内容仍由对应发行验收记录确认。

| 组件 | 本次版本 | 实际包声明与用途 |
|---|---|---|
| PyMuPDF / MuPDF | 1.26.7 / 1.26.12 | `Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License`；本项目按 AGPLv3 分发 |
| PySide6 Essentials | 6.12.0 | `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`；Qt 桌面界面 |
| shiboken6 | 6.12.0 | 同样提供 LGPL-3.0-only / GPL-2.0-only / GPL-3.0-only 选择；PySide6 绑定运行库 |
| Python | 3.14.7 | 使用 Python 软件基金会许可及其随附第三方声明 |
| Tcl / Tk（Tkinter 运行库） | Tcl 9.0.4 / Tk 9.0.4 | 安装器图形界面；实际运行库原始许可分别见 `licenses/Tcl-license.terms.txt` 与 `licenses/Tk-license.terms.txt` |
| Ziamath / Ziafont / latex2mathml | 0.13 / 0.11 / 3.81.1 | MIT；本地公式解析与矢量字形渲染 |
| UnicodeMathML / MathML-to-LaTeX / xmldom | 1.0.7 / 1.8.0 / 0.9.10 | MIT；微软线性公式及 MathML 转换 |
| STIX Two Math / DejaVu Sans | 2.11 b159 / 2.37 | SIL OFL 1.1 / Bitstream Vera 与 DejaVu 条款；许可见公式资源目录 |
| OpenSSL | 3.5.7 | Apache-2.0；Python HTTPS，保留原始许可与 ACKNOWLEDGEMENTS |
| SQLite | 3.50.4 | 公有领域声明；CPython `_sqlite3` 的运行库，用于本地文档索引。对应 Windows 源码依赖由 CPython `PCbuild` 固定为 `sqlite-3.50.4.0` |
| Mesa / LLVM | 11.2.2 / 3.6.2 | 软件 OpenGL；保留 MIT、Illinois/NCSA 及附属声明 |
| PyInstaller | 6.22.3 | 保留引导程序例外及静态 zlib 1.3.2 原始声明 |

公式组件的上游链接、固定版本、JavaScript 重建命令和完整许可证见源码包 `assets/formula`；运行包对应目录为 `app/PaperDesk/_internal/assets/formula`。

本软件的部分功能使用 FreeType Project（https://www.freetype.org）提供的字体处理。
MuPDF 所附 FreeType、JPEG、OpenJPEG、HarfBuzz、Brotli、MuJS、jbig2dec、颜色处理库
及内嵌字体等的原始许可与 README 一并保留于 `licenses/third-party/mupdf`。
该源码声明集合也包含上游可选/构建组件，不表示其中每项都编入本程序。

PyMuPDF wheel 的 `COPYING` 是双许可短声明，已原样保留为 `licenses/PyMuPDF-COPYING.txt`；包 metadata 已原样保留。开源授权详细条件以 GNU AGPLv3 为准，商业授权以 Artifex 合同为准。[PyMuPDF 许可说明](https://pymupdf.readthedocs.io/en/latest/about.html)

Qt for Python 同时有开源与商业授权路线。实际 wheel 中还带有 `LicenseRef-Qt-Commercial.txt`，已原样保留；该文件本身不表示本交付取得商业授权。[Qt for Python 许可证页面](https://doc.qt.io/qtforpython-6/licenses.html)

打包版本使用独立的 Qt/PySide6 动态库，请保留整个运行目录及许可文件，不将 DLL 合并、锁死或移除替换能力。开源许可分发还涉及对应源代码、声明及接收者权利；再次分发时应保留本项目源码和构建方法，并处理所有实际随包第三方运行库的义务。

Windows OCR、Windows PowerShell 及系统字体由 Windows 提供。Xiaomi-OCR-0 是可选本机扩展，PaperDesk 提供适配器、部署说明和运行接口。模型权重、模型文件及 PyTorch 由用户向各自上游获取。项目素材的范围见 [素材说明](docs/ASSETS.md)。

完整运行库与安装器附属组件来源见 [licenses/RUNTIME_SOURCES.md](licenses/RUNTIME_SOURCES.md)。
原始声明、原始源码地址和逐文件哈希列在 `licenses/THIRD_PARTY_FILES.json`，对应源码
归档清单为 `licenses/THIRD_PARTY_SOURCES.json`。Qt 插件的附属许可保留在各模块目录。
Tcl 安装器的 LibTomMath、zlib、Public Suffix List（MPL 2.0）与时区数据，CPython 的
bzip2、libffi、XZ/liblzma、libmpdec、zlib-ng、Zstd、Expat、HACL*、pyzstd 等原始通知
一并保留；不将这些组件笼统地仅标为 Python 许可。

Microsoft Visual C++ 运行库由用户从微软官方下载，1.7.2 起不随程序、启动器或
Setup 转发其 DLL。来源核实不等同于取得再分发授权；前置安装和库替换说明见
[第三方构建说明](docs/THIRD_PARTY_BUILD.md)。正式公开流程见
[发行检查](docs/PUBLIC_RELEASE.md)。Windows x64 的机器可读组件清单见 [CycloneDX SBOM](docs/SBOM.cdx.json)。

构建工具 PyInstaller 如用于生成可执行程序，其引导程序和例外条款以该工具随附许可为准；对应声明应随最终打包产物保留。构建工具的许可不会代替应用及其他依赖的许可。
