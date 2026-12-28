# 第三方源码、构建与替换

本目录记录本次 Windows x64 发行所用运行库的对应源码。PaperDesk 没有修改这些
上游库的源码；实际二进制来自固定版本的官方 Python 安装与 PyPI wheel。源码
归档、版本、原始下载地址、文件大小和 SHA-256 见
[`THIRD_PARTY_SOURCES.json`](../licenses/THIRD_PARTY_SOURCES.json)。
原始声明的出处与逐文件哈希见
[`THIRD_PARTY_FILES.json`](../licenses/THIRD_PARTY_FILES.json)。
许可文件使用较短的本地文件名，原始目录、归档成员名和内容哈希全部保留在索引中。

## 获取配套源码

发行目录同时提供 PaperDesk 源码 ZIP 和第三方源码补充 ZIP。补充包中的 `archives`
保留上游压缩包原字节，未执行、修改或重新压缩归档内部的内容。
也可从本源码目录执行：

```powershell
python fetch_third_party_sources.py --directory .build/third-party-sources
python fetch_third_party_sources.py --directory .build/third-party-sources --verify-only
```

脚本只下载并验证清单，不安装依赖、不编译、不接触文档或密钥。已有同名文件但
哈希不符时会停止，不覆盖。离线 OCR 模型、PyTorch 和用户数据均不在补充包内。

## PyMuPDF 与 MuPDF

PyMuPDF 1.26.7 的 `setup.py` 明确指定 MuPDF 1.26.12；二者版本不同是上游配置。
使用 PyMuPDF 归档中的 `setup.py`、`pipcl.py`、`pyproject.toml`、`scripts` 和
`src` 作为构建入口，保留其 MuPDF 配置与包装层生成逻辑。设置
`PYMUPDF_SETUP_MUPDF_BUILD` 为解压后的 MuPDF 1.26.12 源码目录，可避免构建时
再次下载。Windows 构建需要上游要求的 MSVC、SWIG 和 Python 开发工具。

MuPDF 使用完整 `mupdf-1.26.12-source.tar.gz`，其中的 `thirdparty` 一并保留。
不要用不含子模块的 GitHub 自动归档替代它。第三方许可除根 `COPYING` 外，还在
`thirdparty` 各组件的许可文件和源文件头；原文另收录于 `licenses/third-party`。
本项目按 AGPLv3 路线分发，未声称持有 Artifex 商业许可。

## Qt / PySide6 / Shiboken

Qt 6.12.0 的 QtCore、QtGui、QtWidgets、QtNetwork、QtOpenGL、平台/TLS 插件对应
qtbase；QtQml/QtQuick 对应 qtdeclarative；SVG 对应 qtsvg；额外图像插件对应
qtimageformats；翻译对应 qttranslations。Python 绑定及 Shiboken 对应
pyside-setup 6.12.0。各源码归档保留 `LICENSES`、`qt_attribution.json` 和具体许可文件。

在 Windows x64 的兼容 MSVC 开发环境中，以 Qt 官方 `configure.bat` / CMake
构建共享库，依次构建上述模块；然后依据 pyside-setup 内的构建文档，使用匹配的
Python ABI、Qt 6.12 库和 Shiboken 构建绑定。当前官方绑定为
`cp310-abi3-win_amd64`，在应用的 Python 3.14 上运行；不是 Python 3.14 专用
绑定 ABI。源码清单包含实际归档内的上游固定提交。
不能把任意最新 Qt DLL 混进原有目录来代替 ABI 匹配的库。

接收者可以修改 LGPL 库、替换兼容动态库，或用修改后的库重建 PaperDesk；允许为
调试这些修改而进行逆向工程。项目不对这些权利增加限制。为避免正常的损坏检测将
自定义库误判，应使用本项目公开的构建脚本重建，随后由 `release.py` 生成新的
完整性清单；不需要开发者的签名、秘密或服务授权。勿将自定义产物冒充原始发行。

软件 OpenGL 来自 Qt 的 Mesa 11.2.2 / LLVM 3.6.2 预构建包。随包保留其 MIT、
Illinois/NCSA 及附属组件原文，以及 Qt 固定安装脚本和历史构建资料。已核对实际
DLL 的 PE 节与官方预构建，但未复现 Qt 历史构建提及的全部额外补丁；不声称可
逐字节重建其签名二进制。PaperDesk 主画布使用 Qt Raster 绘制。

## CPython、安装器与启动器

CPython 3.14.7 使用其 `PCbuild/build.bat`、`PCbuild/get_externals.bat` 和对应
源码树构建。外部依赖以该标签的版本锁定为准，不自行改用最新版。
附带 Tcl 9.0.4.0 / Tk 9.0.4.1 源码、Tcl 使用的 LibTomMath 1.3.0 与 zlib 1.3.2、
Public Suffix List 和时区数据；保留 PSF、BSD/MIT、MPL 2.0 等各自通知。
CPython 内含的 HACL*、Expat、pyzstd 等声明也单独记录。

OpenSSL 3.5.7 来自 CPython 的固定依赖树，仅保留无 `-x64` 后缀的一对 DLL。
构建环境 PATH 中额外的 OpenSSL 3.6.5 由打包策略过滤。
已检查的 Windows x64 便携包包含 Qt 的 Schannel、
OpenSSL 和 certificate-only TLS 插件。插件在包内的存在不足以判断一次连接所用的后端。
主程序、启动器和安装器统一使用 `build_policy.py` 过滤。

便携程序的 `_sqlite3.pyd` 与 `sqlite3.dll` 用于本地文档索引。已核对的 CPython
3.14.7 `PCbuild/get_externals.bat` 指向 [sqlite-3.50.4.0](https://github.com/python/cpython-source-deps/tree/sqlite-3.50.4.0)，
SQLite 运行时报告 3.50.4。该源码定位可以在 CPython 主归档内核对。固定 Windows
SQLite 源码归档已纳入本地第三方补充包校验清单。

PyInstaller 6.22.3 的引导程序对应其完整源码、`COPYING.txt` 例外条款，以及
静态 zlib 声明。必要时在兼容工具链中按其 `bootloader` 构建说明重建引导程序，
再执行项目 `build.ps1`。PyInstaller 的例外不改变应用和其他库自身的许可。

## Microsoft 运行库前置

新发行不转发 Microsoft VC Runtime DLL 或其安装器；Universal CRT 与
`api-ms-win-*` 系统转发库直接使用支持基线 Windows 10/11 的系统版本。
运行 PaperDesk **Setup 之前**，
先安装微软官方当前受支持的 **Visual C++ v14 Redistributable x64**，版本建议
不低于 14.51.36247.0，以对齐本次 CPython 构建。官方下载：
[x64 安装器](https://aka.ms/vc14/vc_redist.x64.exe)；
[支持版本与说明](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist)。
由用户直接从微软获取并接受其条款，PaperDesk 不代为接受或静默安装。

缺少运行库可能导致程序在界面启动前显示 `Failed to load Python DLL` 或缺少
`VCRUNTIME140` / `MSVCP140` 的系统错误；安装官方 x64 运行库后重试。
本次在已有 14.50.35719.0 的 Windows 机器上通过了系统库加载与运行测试，但这
不是官方最低兼容版本承诺，也不等同于全新 Windows 虚拟机验收。

系统未启用长路径时，安装器会在解包前检查目录长度；若提示路径过长，请选择
较短的安装目录，例如 `D:\Applications\PaperDesk`。无需更改系统注册表。

## 公式与字体

Ziamath 0.13、Ziafont 0.11、latex2mathml 3.81.1 使用对应源码归档。
STIX Two Math 2.11 b159 与 DejaVu Sans 2.37 是上述 wheel 内的字体，保留原字体
许可；本次不修改字体。UnicodeMathML 1.0.7、MathML-to-LaTeX 1.8.0 和其锁定的
xmldom 0.9.10 保留 npm 原包与构建来源；具体 JavaScript 转换命令见
[`assets/formula/README.md`](../assets/formula/README.md)。

## 机器可读清单

从源码根目录运行以下离线命令，核验本地原始声明与已缓存的源码归档，并从
`VERSION` 生成 Windows x64 的 [CycloneDX SBOM](SBOM.cdx.json)。

```powershell
python -B generate_sbom.py --output docs/SBOM.cdx.json --verify-archives .build/third-party-sources
```

生成器省略时间戳，使同一组输入得到相同字节。SBOM 记录主要组件及已核实的嵌套
组件，原始声明和上游归档仍以许可索引为准。组装完整性标为 `incomplete`，
因为清单尚未细化至 Qt 和 MuPDF 的全部嵌套运行库，也未与候选版最终成品逐项匹配。

这些资料提供版本与来源对应、原始许可和重建入口；上游二进制的编译器环境、
时间戳和签名不保证可逐字节复现。本项目的发行校验和仅用于完整性验证，不是代码签名。
