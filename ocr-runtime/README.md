# Optional offline AI OCR runtime

See the [PaperDesk OCR setup guide](../docs/AI_OCR_SETUP.md) for installation, application settings, and troubleshooting. Windows OCR and cloud AI OCR work independently of this runtime. The portable application does not include local model weights, PyTorch, or this Python environment.

The offline backend runs the official Xiaomi-OCR-0 model on the Windows CPU in a separate, cancellable process. It does not need CUDA, ROCm, WSL, Ollama, or an HTTP server. Install a full x64 Python 3.13 distribution, then run this command from the source root in PowerShell 7:

```powershell
pwsh -NoProfile -File .\ocr-runtime\install.ps1
```

If the default directory on a writable, fixed D: drive is unavailable, the installer uses `%LOCALAPPDATA%\PaperDesk-Runtime\Xiaomi-OCR-0`. Use `-RuntimeRoot` to choose a writable directory on another drive, and `-PythonPath` to select an existing x64 Python 3.13 executable. Both are optional. Reserve 6–8 GB of free disk space for the install, caches, and temporary files. One installation used about 2.84 GB after setup: 1.767 GB for the model, 0.884 GB for the environment, and 0.188 GB for caches.

Copy the `Local Python` and `Local model` paths printed by the installer into **识别与阅读 → AI OCR 配置 → 本地离线模型**. The first points to the virtual environment's `env\Scripts\python.exe`, and the second points to the downloaded model directory. **验证配置** loads the model using the current entries without uploading data, downloading files, or saving the entries. Close the dialog with **保存** to apply them for the current run.

Installation requires Internet access for the pinned dependency versions and the pinned model revision. At recognition time, `runner.py` uses only local files and disables remote repository code. It normally uses four CPU threads (maximum six). One process can retain the loaded model across requests. Cancelling an active request first asks inference to stop and retain the model; if the process does not respond in time, it is terminated. The runtime unloads after five minutes of idle time or when PaperDesk closes.

This model returns text, Markdown, tables, or LaTeX. It does not provide the positioned text required for a searchable PDF layer. Use the separate Windows OCR command for that; check AI OCR formulas and table structure against the original page.

Xiaomi Research distributes [Xiaomi-OCR-0](https://huggingface.co/xiaomi-research/Xiaomi-OCR-0) under Apache-2.0. The installer requests upstream `LICENSE*` files along with the pinned model files. The Python dependencies and [PaperDesk](../LICENSE) retain their own licenses.
