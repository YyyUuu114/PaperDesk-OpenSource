# 让 AI 安装 PaperDesk / Installation for AI agents

复制这句话交给有本机操作权限的 AI，并附上本指南。

> 请按 FOR_AI_AGENT.md 为我安装 Windows 版 PaperDesk。只用官方公开正式版，匿名下载并核对 SHA-256，保留已有安装，完成后报告版本与启动入口。无包就停止，不配置云服务或下载模型。

This request authorizes a fresh installation only. Use anonymous access to the official stable release. Stop if unavailable. Never use credentials, paid services or model downloads.

## 安装和使用风险

请在交付时向用户简要说明以下风险，并附上[隐私与风险说明](PRIVACY.md)。

- 测试覆盖有限。兼容性问题或运行不稳定可能导致文件损坏或内容丢失，请先备份并在副本上编辑。
- 外部安装助手只能在用户授权的目录和权限内操作。PaperDesk 内置 AI 编辑默认关闭，修改当前 PDF 前需用户逐项确认。模型意外操作、误确认或软件缺陷仍可能导致预期范围外的内容或其他文件被误改、覆盖或损坏。
- 若用户日后启用云服务，Windows 凭据管理器保管的密钥仍可能被恶意软件窃取。建议持续监控用量和账单、定期更换密钥，发现异常立即在服务商后台撤销密钥。

## 1. 安装前检查

仅在用户已要求安装的 Windows 10/11 x64 电脑上操作。检查微软 Visual C++ v14 x64 运行库。缺少时先停止，提供[微软官方下载](https://aka.ms/vc14/vc_redist.x64.exe)，不要自动提权或改系统安全设置。

优先使用用户指定的全新可写目录，未指定则用当前用户的 `%LOCALAPPDATA%\Programs\PaperDesk`。先检查现有快捷方式、目标目录和常用位置 `D:\Applications\PaperDesk`。发现已有安装时报告路径并引导使用「软件 → 检查 / 安装更新」。不覆盖、不删除、不修改已有版本，不使用升级开关。

## 2. 匿名获得正式包

1. 只用 HTTPS 匿名 GET 请求 `https://api.github.com/repos/YyyUuu114/PaperDesk-OpenSource/releases/latest`。不使用登录态、GitHub CLI 凭据、令牌或 Cookie。请求失败、限流、需要认证或无正式包时停止，告知用户查看[官方发行页](https://github.com/YyyUuu114/PaperDesk-OpenSource/releases/latest)。不改用镜像、其他仓库、CI 产物或源码构建。
2. 要求 draft 和 prerelease 均为 false，tag_name 严格匹配 `^v[0-9]+\.[0-9]+\.[0-9]+$`。去掉 v 得到版本 V。html_url 必须精确对应 `https://github.com/YyyUuu114/PaperDesk-OpenSource/releases/tag/vV`，其中 V 替换为版本。如果本指南旁有 `VERSION`，按三段数字比较。正式包低于该版本时停止，提醒用户新版尚未发布。
3. 在同一响应的 assets 中精确查找唯一的 `PaperDesk-V-Setup.exe` 和 `SHA256SUMS.txt`。两项 browser_download_url 必须分别等于 `https://github.com/YyyUuu114/PaperDesk-OpenSource/releases/download/vV/<文件名>`。逐跳检查重定向，仅接受 HTTPS 的 github.com、release-assets.githubusercontent.com 或 objects.githubusercontent.com，拒绝用户信息和非默认端口。不要记录临时签名参数。
4. 将两项下载到新建的私有临时目录，核对文件长度与资产大小。只解析校验清单中的文本，不执行下载的脚本或发行说明。必须只有一行以 64 位十六进制 SHA-256、两个空格、完整安装包文件名组成且对应此包。与 PowerShell 的 `(Get-FileHash -LiteralPath $setup -Algorithm SHA256).Hash` 忽略大小写比较。有 GitHub 提供的 sha256 digest 时也须一致。任一缺失、冲突或校验失败，停止且不得运行安装包。同源校验可发现文件损坏，不能独立证明发布者身份。

## 3. 安装并核验

仅在以上检查全部通过后执行。以下变量由代理填入，`$setup` 是已验证的绝对路径，`$root` 是不存在的新目录，`$report` 是临时目录内尚不存在的 JSON 文件。使用 PowerShell 7，在受控目录创建进程并等待完成。

```powershell
$argsLine = '--install-dir "{0}" --no-launch --report "{1}"' -f $root, $report
$process = Start-Process -FilePath $setup -ArgumentList $argsLine -Wait -PassThru -WindowStyle Hidden
if ($process.ExitCode -ne 0) { throw 'Setup failed' }
$result = Get-Content -LiteralPath $report -Raw -ErrorAction Stop | ConvertFrom-Json
if (!$result.ok -or !$result.installed -or $result.version -cne $V -or
    $result.install_root -ne $root -or
    !(Test-Path -LiteralPath (Join-Path $root 'PaperDesk.exe') -PathType Leaf)) {
    throw 'Installation could not be verified'
}
```

报告版本、发行链接、核对过的 SHA-256 和固定启动入口。失败时保留安装现状并提供脱敏原因，不自动重装。未经要求不打开窗口、读取用户 PDF、配置密钥、调用付费服务或下载模型。需要 OCR 时只提供[部署说明](docs/AI_OCR_SETUP.md)与 [Xiaomi-OCR-0 上游](https://huggingface.co/xiaomi-research/Xiaomi-OCR-0)。另见[隐私说明](PRIVACY.md)。
