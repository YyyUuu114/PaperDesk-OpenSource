# 开源发行资料与发布流程

每次发行使用独立的版本号和 Git 标签。已发行的文件和标签保持不变，
如需修正，请递增版本号并重新构建。

## 已纳入发行的资料

- 应用 AGPLv3 原文、固定版本依赖的原始许可/版权/NOTICE、逐文件来源和 SHA-256。
- Qt 实际模块与插件、Mesa/LLVM、PyMuPDF/MuPDF、CPython/安装器附属依赖、
  公式组件和字体的对应源码定位；原始归档放单独的第三方源码补充包。
- Python 与 OpenSSL 的官方来源核对；Qt 含 Schannel、OpenSSL 和纯证书后端，构建时排除
  从机器 PATH 误收的 OpenSSL 3.6.5。Microsoft VC Runtime 改为微软官方外部前置。
- LGPL 库修改/替换与重建说明，以及当前未实现字节级复现的历史构建细节。
- 离线 OCR [独立配置教程](AI_OCR_SETUP.md)；主程序与源码补充包均不含模型权重、
  PyTorch、个人文档、聊天记录、密钥或本机环境。

索引：[运行库来源](../licenses/RUNTIME_SOURCES.md)、
[原始文件清单](../licenses/THIRD_PARTY_FILES.json)、
[源码归档清单](../licenses/THIRD_PARTY_SOURCES.json)、
[第三方构建说明](THIRD_PARTY_BUILD.md)。

## 每次发行必须执行

1. 从干净标签构建；保留提交、版本与 dirty 标志。严格使用 `SOURCE_FILES.txt` 和
   许可文件清单。缺失或被改写的许可原文必须导致打包失败。
2. 检查便携版、独立启动器、Setup 的 CArchive 及其内嵌便携包，确认版本、哈希、
   目录结构、原始声明一致，且不含被排除的外来 OpenSSL 或 VC Runtime DLL。
3. 跑相关源码测试、打包主程序和安装器 `--smoke-test`；验证系统运行库实际加载、
   Qt TLS 与 Python HTTPS。真实收费 API 与模型下载不作为自动回归。
4. 同时提供应用源码 ZIP、第三方源码补充 ZIP、校验文件和安装/便携产物。
   单独下载 Setup 的用户也应能从发行页获得相同版本源码与说明。
5. 在目标 Windows 环境验证微软运行库的安装流程，记录系统版本和已有的依赖。
   在已安装运行库的环境中通过测试，仍需另行验证全新系统的首次安装。
   SHA-256 可用于核对文件完整性，不能代替代码签名。

资料说明对应实际版本与来源，不表示取得 Qt/Artifex 的商业许可，也不代用户接受
微软条款。第三方原许可始终保留其效力；未来依赖版本或组件变化时须重新核对。
