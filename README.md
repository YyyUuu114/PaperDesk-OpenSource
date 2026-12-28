# <img src="assets/paperdesk-128.png" width="48" height="48" align="middle" alt=""> PaperDesk

[English](README.en.md) · [下载](https://github.com/YyyUuu114/PaperDesk-OpenSource/releases/latest) · [让 AI 帮你安装](FOR_AI_AGENT.md) · [隐私](PRIVACY.md) · [安全报告](SECURITY.md)

PaperDesk 是 Windows 10/11 x64 的本地 PDF 编辑器。你可以调整页面顺序、修改文字、批注或编辑公式。基础编辑无需 API 密钥，也无需下载模型。

> [!WARNING]
> **请先备份原件，在副本上编辑。** 测试覆盖有限，部分系统或 PDF 可能遇到兼容性问题、运行不稳定或崩溃，编辑和保存时可能丢失内容或损坏文件。请另存并重新打开核对。
>
> **逐项核对 AI 编辑提案。** 内置工具默认关闭，需你点击「应用」才会修改当前 PDF。模型可能误解要求或受文档中指令的干扰。即使有这些限制，模型的意外操作、误确认或软件缺陷仍可能导致预期范围以外的内容或其他文件被误改、覆盖或损坏。
>
> **持续监控 API 用量和账单，定期更换密钥。** Windows 凭据管理器保管已保存的密钥，但仍有被恶意软件窃取的风险。发现异常请立即在服务商后台撤销密钥。详见[隐私与风险说明](PRIVACY.md)。

## 功能

- 页面拖动排序、删除、旋转、分节书签、合并与提取。
- Ctrl+S 覆盖当前文件、另存为切换路径、保存副本保留当前文件；原子保存及外部修改冲突检测。
- 在画布单击定位光标、拖动选择文字、直接输入；文本框移动与缩放。
- 原文选字与批注直接跟随 PDF 字形坐标，保留字体、粗斜体、字号及原有排版。
- 顶部工具提供抓手、键入和框选。框选页面任意区域后，可直接高亮、转换公式或加入 AI 对话；单独的「AI OCR」位于「识别与阅读」。
- 自由荧光笔、选词高亮、便签批注，以及图片插入与替换。
- 点击「识别与阅读 → 同屏翻译」，在 API 额度确认框中选择「逐页翻译」或「全文翻译」。逐页模式只翻当前页和随后翻到的页；全文模式会继续翻译整份文档。两种模式默认单页滚动，退出后恢复原设置。原文和译页并排显示，共享选区与荧光笔，可调节分栏宽度或解除同步滚动。译文优先排入原位置，图片、公式及背景按原页显示。无法安全排入的段落可点选查看译文。纯扫描页保留原图。
- Windows 整页 OCR 带位置，校对后可加入 PDF 搜索层；AI OCR 支持本地模型或独立配置的云端视觉模型，本机模式松开选框开始识别，云端模式需确认发送，结果显示在选框旁。本地模型在进入 AI OCR 模式时预热。
- AI 对话支持 OpenAI / DeepSeek、自定义模型、本页画面、整份 PDF 或全文 Markdown。选区可加入对话，在整书模式下按术语查找其他页。首次确认允许保存后，对话以明文 Markdown 存在 PDF 同目录。「＋ → 聊天隐私」可打开临时聊天、停用自动保存或清理记录和缓存。
- 当前 Windows 用户已确认的服务、模型和发送范围在重启和更新后仍有效，也适用于其他文档。可在「聊天隐私」重置或开启逐次核对。受保护文档需逐次确认。详见[隐私说明](PRIVACY.md)。
- Windows 凭据管理器加密保存密钥，界面仅显示配置状态；上下文缓存用量、成本估算、输出长度与运行额度控制。
- 按屏幕 DPI 与缩放倍率重新渲染 PDF，支持紧凑的高 DPI 界面。
- 独立进程绘制页面，缩略图按页面横竖比例排布并按可见区域加载；复杂页面绘制期间仍可切页、缩放或打开其他文档。

![PaperDesk 工作区，三页合成降雨报告、页面缩略图和编辑侧栏](docs/images/workspace.png)

## 在 AI 对话中编辑当前页

打开可编辑的 PDF，在 AI 侧栏点「＋」，选择本页、整个 PDF 或 MD 作为本轮参考资料。需要修改时，在同一菜单开启「编辑当前 PDF」。例如，可以让 AI 参考全文，给当前页添加批注。侧栏会列出操作、页码和具体内容；点击「应用」直接修改正在编辑的文档，后续修改也积累在这一份 PDF 中。每条修改可以单独撤销（Ctrl+Z）或重做（Ctrl+Y），按 Ctrl+S 保存。开启自动保存时，同目录的对话 Markdown 会保留操作回执。

工具支持文字和区域高亮、荧光笔画线、批注、添加文本框、插入图片、插入公式及将选区转换为公式。插图时在「＋」菜单中选择本地图片，模型通过临时编号指定摆放位置。每次发送最多产生一条当前页建议；更换文档或另存为后需重新开启编辑。

## 下载与升级

在 GitHub 仓库首页的**右侧栏找到 Releases（发行版）**，点击最新版本，再展开 **Assets（附件）** 下载。窄屏布局中该入口可能移到页面下方，也可直接打开 [最新 Release 下载页](https://github.com/YyyUuu114/PaperDesk-OpenSource/releases/latest)。首次安装选择 `PaperDesk-版本-Setup.exe`；同主版本升级选择 `PaperDesk-版本-windows-x64-portable.zip`。`source.zip` 和 `third-party-sources.zip` 是源码资料，日常运行无需下载；GitHub 的 Packages 不是本软件的下载入口。

下载同一版的 `SHA256SUMS.txt`，在 PowerShell 用 `Get-FileHash -Algorithm SHA256 -LiteralPath <下载文件路径>` 核对同名条目。若没有可匿名下载的对应包、缺少校验值或哈希不符，请停止。

安装器默认安装到 `D:\Applications\PaperDesk`，也可选择其他位置。以后使用桌面快捷方式或安装目录里的固定 `PaperDesk.exe` 启动。

运行 Setup 或便携版前，请先安装微软官方
[Visual C++ v14 x64 运行库](https://aka.ms/vc14/vc_redist.x64.exe)
（建议 14.51.36247.0 或更高的受支持版本）。本包不转发微软运行库或安装器。
具体前置要求与缺失时的排错见[运行库说明](docs/THIRD_PARTY_BUILD.md#microsoft-运行库前置)。

```text
D:\Applications\PaperDesk\
├─ PaperDesk.exe          固定启动入口
├─ current.json           当前版本指针
└─ versions\<版本号>\        独立版本目录
```

同主版本更新：打开「软件 → 检查 / 安装更新」，选择本地便携 ZIP，或检查本仓库的 GitHub Release。仅使用可匿名访问的正式发行版。软件自动校验并安装，重启生效，无需反复解压；上一版保留，可在同一窗口回退。主版本升级使用新的基线安装器。便携 ZIP 也支持独立解压运行。

升级与回退细节见 [UPGRADING.md](UPGRADING.md)，版本变化见 [CHANGELOG.md](CHANGELOG.md)。完整操作说明见 [使用说明.md](使用说明.md)。

第三方来源、原始许可与对应源码见
[运行库资料](licenses/RUNTIME_SOURCES.md)和[构建说明](docs/THIRD_PARTY_BUILD.md)。

## 当前边界

这是持续开发中的桌面应用。原文选择、复制与批注保留原排版；实际文本块替换仍可能统一字体、字号与颜色，尚非完整的富文本排版器。公式、上下标及异常字形映射受保护，不会自动无损重排。OCR 搜索层不会把扫描图变成原生文字对象。

基础编辑在本地进行。同屏翻译在确认后按页发送可翻译文字。API Key 通过临时密码弹窗保存至当前 Windows 用户的凭据管理器，由 Windows 保护，不写入源代码或普通配置文件。弹窗结束后清空，主界面不回填密钥；请求通过预算检查后才由隔离的请求进程读取。AI 对话在点击发送后，按选择向服务商发送问题、附件、选区、相关资料和有界对话上下文；选择云端 AI OCR 后，完成框选或在公式编辑页粘贴图片并确认后会上传所选图片。实际调用效果和费用由对应服务决定；本地额度为估算阈值，不是账户硬限额。

AI 密钥安全输入、DeepSeek 切换与计费说明见 [使用说明.md](使用说明.md)。离线及云端 AI OCR 的安装、验证、费用与排错见 [AI OCR 配置教程](docs/AI_OCR_SETUP.md)。离线环境可安装在自己选择的目录，独立于应用更新；模型权重和 PyTorch 不包含在主程序发行包中。

## API Key 配置与安全

1. 打开 **AI 阅读助手**，选择 OpenAI 或 DeepSeek、模型及对应的官方 API 地址。重启后可继续使用保存的配置。
2. 点击密钥区域的添加/更换按钮，在密码弹窗中输入服务商提供的 API Key 并保存。主界面只显示配置状态，不回填密钥。不同服务地址的密钥分别保存，切换服务后需配置对应密钥。
3. 设置输出长度和本次运行额度，再发送选词释义或整页解释。云端 OCR 请另在 **识别与阅读 → AI OCR 配置** 中选择视觉模型，通过 **管理 API 密钥** 配置；阅读模型与 OCR 模型独立选择。云端 OCR 的 **验证配置** 会发送合成小图，可能产生少量费用。

**如何存储与调用：** PaperDesk 通过 Windows 的 `CredWriteW` / `CredReadW` 使用当前用户的**凭据管理器**，由 Windows 加密保护存储，不使用软件自制密码或宣称固定的加密算法；密钥不写入源代码、普通配置文件或应用日志。输入弹窗关闭后清空。请求通过预算检查后，请求进程才读取密钥，在内存中用于 HTTPS 请求的 `Authorization: Bearer` 认证，并在请求结束后释放相关引用。释放引用不等于保证所有内存副本立即被安全擦除。

PaperDesk 不将密钥上报给开发者，也不经开发者服务器中转。调用模型时，密钥会发送给你选择的 API 服务商用于认证。AI 阅读会发送你勾选的内容及保留的阅读上下文，云端 OCR 会发送框选或粘贴的图片。服务商如何处理这些数据，以其隐私和数据保留政策为准。

请使用权限尽量小的专用密钥，在服务商控制台设置用量告警或额度，并持续核对用量和账单。PaperDesk 的本地费用估算无法限制账户总支出。请勿在 Issue、PR、聊天或截图中透露密钥。怀疑密钥泄露时请先在服务商后台撤销旧密钥，确认设备安全后再生成并配置新密钥。

## 可选：部署本地 AI OCR

**不安装本地模型也能使用 PDF 编辑、批注、AI 阅读和 Windows OCR。** 配置云端视觉模型后，框选识别及公式页粘贴图片识别这两项功能均可替代本地 AI OCR，无需下载本地模型。替代的是功能入口，并不保证识别质量、速度或结果一致；不部署本地模型会缺少**断网 AI OCR**和**图片完全在本机处理**的能力。若既不部署本地模型也不配置云端视觉模型，这两项 AI OCR 功能不可用；Windows OCR 整页识别及搜索层仍可独立使用（需系统识别语言）。

PaperDesk 仅提供 OCR 接口和[部署指导](docs/AI_OCR_SETUP.md)。[Xiaomi-OCR-0 上游模型](https://huggingface.co/xiaomi-research/Xiaomi-OCR-0) 由 Xiaomi Research 提供，模型权重和 PyTorch 不随应用提供。决定部署前请先阅读上游许可和运行环境要求。

## 从源码运行

推荐 Windows 10/11 x64、CPython 3.14.7 和 PowerShell 7。系统需提供常规中文与数学字体。Windows OCR 依赖已安装的系统识别语言。

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r source/requirements.txt
.venv/Scripts/python.exe source/launcher.py
```

在仓库根目录运行与 CI 相同的离屏检查。全量测试还包含会显示安装窗口的 Windows 专项，适合单独的测试环境。

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
$env:PYTHONPATH = 'source'
.venv/Scripts/python.exe -B -m unittest tests_agent_history tests_ai_privacy tests_agent_safety tests_pdf_links tests_release tests_third_party_sources tests_public_source
```

构建 Windows 便携版：

```powershell
pwsh -File build.ps1
```

构建使用固定依赖与独立虚拟环境。`VERSION` 是应用及发行包版本号的唯一来源；同一版本的发行资产不得覆盖重发，修复后递增版本号。

默认产物位于 `releases/版本/`。发行构建要求 Windows x64 版 CPython 3.14.7，与配套源码和许可清单对应。可用 `-PythonExecutable` 指定解释器。已有依赖完全匹配的构建环境可另加 `-UseExistingEnvironment`，跳过创建环境和安装依赖。构建脚本在 `.build` 内准备 Tcl/Tk 资源，不修改系统 Python。正式发行需先提交并标记对应版本，检查源码测试与打包程序的 `--smoke-test` 结果。

## 版本与源码

采用 `主版本.次版本.修订版本`，Git 标签为 `v版本号`。开发中的功能调整递增次版本，兼容修复或发行修订递增修订版本。每个正式发行对应一个源码提交、一个标签和一份带校验值的发行资产。

本仓库的提交历史从首个开源版本开始。更早的功能变化见 [更新日志](CHANGELOG.md)。安装包、便携版和对应源码可在 [Releases](https://github.com/YyyUuu114/PaperDesk-OpenSource/releases) 下载。

## 许可

应用源码采用 AGPL-3.0。第三方组件保留各自许可；详情见 [LICENSE](LICENSE)、[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 和 `licenses/`。

贡献与发布要求见 [CONTRIBUTING.md](CONTRIBUTING.md)。
