# <img src="assets/paperdesk-128.png" width="48" height="48" align="middle" alt=""> PaperDesk

[中文](README.md) · [Download](https://github.com/YyyUuu114/PaperDesk-OpenSource/releases/latest) · [Agent installation](FOR_AI_AGENT.md) · [Privacy](PRIVACY.md) · [Security](SECURITY.md)

PaperDesk is a local PDF editor for Windows 10/11 x64. Rearrange pages, edit text, highlight passages and work with equations without an API key or a model download.

> [!WARNING]
> **Back up originals and edit copies.** Test coverage is limited. Compatibility problems, instability or crashes during editing and saving can cause data loss or file corruption. Save to a new file and reopen it to check the result.
>
> **Review each AI proposal.** Built-in editing tools are off by default and require you to click Apply to change the current PDF. A model can misinterpret requests or follow instructions embedded in a document. Unexpected model actions, mistaken approvals or software defects could still change, overwrite or damage content or other files beyond the intended scope.
>
> **Monitor API usage and billing continuously and rotate keys regularly.** Malware could steal keys even when stored in Windows Credential Manager. If you suspect misuse, revoke the key immediately with your provider. See [Privacy](PRIVACY.md).

## Features

- Drag thumbnails to reorder pages. Use Save a Copy before editing originals. Text replacement may change fonts or layout. Complex mathematical text is protected against unsafe edits.
- Windows OCR uses installed language packs. Review the result before adding a search layer. Scanned images remain images.
- PaperDesk provides an OCR interface and [deployment instructions](docs/AI_OCR_SETUP.md). [Xiaomi-OCR-0](https://huggingface.co/xiaomi-research/Xiaomi-OCR-0) is distributed separately by Xiaomi Research. Model weights and PyTorch are excluded from the application.
- Optional side-by-side translation, chat and cloud OCR send relevant text, images or attachments to the configured provider and may incur charges. Review the selected content before sending. Chat history can be saved as Markdown beside the PDF. Credentials use Windows Credential Manager. Local cost estimates cannot enforce provider spending limits.

![PaperDesk showing a synthetic three-page rainfall report, thumbnails and editing panel](docs/images/workspace.png)

## Edit the current page in AI chat

Review proposed AI edits before applying them to the current page. Undo with Ctrl+Z and save with Ctrl+S.

## Install and update

1. Check that the [Microsoft Visual C++ v14 x64 runtime](https://aka.ms/vc14/vc_redist.x64.exe) is installed.
2. Open the [official stable release](https://github.com/YyyUuu114/PaperDesk-OpenSource/releases/latest). For a first installation, download `PaperDesk-<version>-Setup.exe` and `SHA256SUMS.txt` from that release. Compare the matching entry with `Get-FileHash -Algorithm SHA256 -LiteralPath <path>` in PowerShell. Stop if the public package or checksum is missing or the values differ.
3. Run Setup and choose an installation folder. Start PaperDesk from its shortcut or the top-level `PaperDesk.exe`. For a standalone copy, verify and extract `PaperDesk-<version>-windows-x64-portable.zip` into a new location.
4. For updates within the same major version, choose **软件 → 检查 / 安装更新** and check the official release or select a verified portable ZIP. The previous version is retained for rollback. See [Upgrading](UPGRADING.md).

## Chat privacy

After confirmation, chats are saved as plain Markdown beside the PDF by default. Use **+ → 聊天隐私** to start a temporary session, pause saving, review outbound requests or delete the current record. A whole PDF can include annotations, hidden content and metadata. Protected content can leave the device in decrypted form after separate confirmation. See [Privacy](PRIVACY.md).

PaperDesk remembers approved data scopes for the current Windows user across restarts, updates and documents. Switching to a new service, model or data scope prompts again. Use **+ → 聊天隐私 → 重置首次确认** to reset these choices. Protected documents require separate confirmation each time.

Reopening a conversation restores its messages. To search the full document again, attach the PDF or Markdown in the current session.

## Run from source

Use Windows x64 CPython 3.14.7 and PowerShell 7. Release builds require this exact Python version to match the bundled notices and source inventory. From the repository root run

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r source/requirements.txt
.venv/Scripts/python.exe source/launcher.py
```

See [Contributing](CONTRIBUTING.md), [build requirements](docs/THIRD_PARTY_BUILD.md) and the [change log](CHANGELOG.md). PaperDesk is licensed under [AGPL-3.0](LICENSE). [Third-party components](THIRD_PARTY_NOTICES.md) retain their respective licenses.
