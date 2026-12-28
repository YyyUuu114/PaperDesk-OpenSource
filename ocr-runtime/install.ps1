#Requires -Version 7.0
[CmdletBinding()]
param(
    [ValidateNotNullOrEmpty()][string]$RuntimeRoot,
    [ValidateNotNullOrEmpty()][string]$PythonPath
)
$ErrorActionPreference = 'Stop'

function Get-OcrPythonCandidates {
    # Listing installed interpreters also works with the new Python install manager.
    # Launching `py -3.13` directly could trigger an automatic install.
    $launcher = Get-Command py.exe -CommandType Application -ErrorAction SilentlyContinue
    if ($launcher) {
        try {
            $lines = & $launcher.Source -0p 2>$null
            if ($LASTEXITCODE -eq 0) {
                foreach ($line in $lines) {
                    if ($line -match '((?:[A-Za-z]:[\\/]|\\\\).+?\.exe)"?\s*$') { $Matches[1] }
                }
            }
        } catch { Write-Verbose 'Could not list installed Pythons with py.exe.' }
    }
    foreach ($hive in 'HKCU:', 'HKLM:') {
        foreach ($tag in '3.13', '3.13-64') {
            $key = Get-Item -LiteralPath "$hive\Software\Python\PythonCore\$tag\InstallPath" -ErrorAction SilentlyContinue
            if ($key) {
                $exe = $key.GetValue('ExecutablePath')
                $homePath = $key.GetValue('')
                if ($exe) { $exe }
                elseif ($homePath) { Join-Path $homePath 'python.exe' }
            }
        }
    }
    if ($env:LOCALAPPDATA) { Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe' }
    if ($env:ProgramFiles) { Join-Path $env:ProgramFiles 'Python313\python.exe' }
    Get-Command python3.13.exe, python.exe -CommandType Application -All -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty Source
}

function Test-OcrPython([string]$Path, [switch]$VirtualEnv) {
    if ($Path -match '\\Microsoft\\WindowsApps\\[^\\]+$' -or
        -not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    $venvCheck = if ($VirtualEnv) { ' and sys.prefix != sys.base_prefix' } else { '' }
    $probe = "import sys, sysconfig, venv; print('ok' if sys.version_info[:2] == (3, 13) and sysconfig.get_platform() == 'win-amd64'$venvCheck else 'wrong')"
    try {
        $info = & $Path -I -B -c $probe 2>$null
        return ($LASTEXITCODE -eq 0 -and $info -eq 'ok')
    } catch { return $false }
}

function Find-OcrPython([string]$Path) {
    if ($Path) {
        $resolved = (Resolve-Path -LiteralPath $Path -ErrorAction SilentlyContinue).ProviderPath
        if ($resolved -and (Test-OcrPython $resolved)) { return $resolved }
        throw 'Invalid -PythonPath. Supply a full Windows x64 Python 3.13 installation (python.exe).'
    }
    foreach ($candidate in (Get-OcrPythonCandidates | Select-Object -Unique)) {
        if (Test-OcrPython $candidate) { return $candidate }
    }
    throw 'No Windows x64 Python 3.13 found. Install it separately or pass -PythonPath to its python.exe.'
}

function Initialize-OcrDirectory([string]$Path) {
    [void][System.IO.Directory]::CreateDirectory($Path)
    $probe = Join-Path $Path ('.write-test-' + [guid]::NewGuid())
    $file = [System.IO.FileStream]::new($probe, 'CreateNew', 'Write', 'None', 1, 'DeleteOnClose')
    $file.Dispose()
}

function Test-OcrPreferredDrive {
    $drive = [System.IO.DriveInfo]::new('D:\')
    $drive.DriveType -eq [System.IO.DriveType]::Fixed -and $drive.IsReady
}

function Find-OcrRuntimeDirectory([string]$Path) {
    if ($Path) {
        $directory = [System.IO.Path]::GetFullPath($Path, (Get-Location -PSProvider FileSystem).ProviderPath)
        try { Initialize-OcrDirectory $directory }
        catch { throw "Cannot write to runtime directory '$directory'. Check permissions or pass a different -RuntimeRoot. $($_.Exception.Message)" }
        return $directory
    }
    try {
        if (Test-OcrPreferredDrive) {
            $directory = 'D:\PaperDesk-Runtime\Xiaomi-OCR-0'
            Initialize-OcrDirectory $directory
            return $directory
        }
    } catch { Write-Verbose 'The default D: runtime directory is not writable.' }
    if (-not $env:LOCALAPPDATA) { throw 'Local AppData is unavailable. Supply a writable -RuntimeRoot.' }
    Find-OcrRuntimeDirectory (Join-Path $env:LOCALAPPDATA 'PaperDesk-Runtime\Xiaomi-OCR-0')
}

function Invoke-OcrPython([string]$Executable, [string[]]$Arguments, [string]$FailureMessage) {
    $PSNativeCommandUseErrorActionPreference = $false
    & $Executable @Arguments | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$FailureMessage (Python exit $LASTEXITCODE)" }
}

function Install-OcrRuntime([string]$Path, [string]$BasePython) {
    $python = Find-OcrPython $BasePython
    $runtimeDir = Find-OcrRuntimeDirectory $Path
    $venv = Join-Path $runtimeDir 'env'
    $runtimePython = Join-Path $venv 'Scripts\python.exe'
    $modelDir = Join-Path $runtimeDir 'models\Xiaomi-OCR-0'
    $environment = @{
        TEMP = Join-Path $runtimeDir 'tmp'
        TMP = Join-Path $runtimeDir 'tmp'
        PIP_CONFIG_FILE = 'nul'
        HF_HOME = Join-Path $runtimeDir 'cache\huggingface'
        HF_HUB_CACHE = Join-Path $runtimeDir 'cache\huggingface\hub'
        HF_XET_CACHE = Join-Path $runtimeDir 'cache\huggingface\xet'
        TORCH_HOME = Join-Path $runtimeDir 'cache\torch'
        HF_HUB_DISABLE_TELEMETRY = '1'
    }
    $pipCache = Join-Path $runtimeDir 'pip-cache'
    foreach ($directory in @($modelDir, $pipCache, $environment.TEMP, (Join-Path $runtimeDir 'qa'))) {
        [void][System.IO.Directory]::CreateDirectory($directory)
    }
    Write-Host "Runtime directory: $runtimeDir"
    $previous = @{}
    try {
        foreach ($name in $environment.Keys) {
            $previous[$name] = [System.Environment]::GetEnvironmentVariable($name, 'Process')
            [System.Environment]::SetEnvironmentVariable($name, $environment[$name], 'Process')
        }
        if (-not (Test-Path -LiteralPath $runtimePython -PathType Leaf)) {
            Invoke-OcrPython $python @('-I', '-m', 'venv', $venv) 'Failed to create isolated environment.'
        }
        if (-not (Test-Path -LiteralPath (Join-Path $venv 'pyvenv.cfg') -PathType Leaf) -or
            -not (Test-OcrPython $runtimePython -VirtualEnv)) {
            throw "The OCR environment at '$venv' is not a usable Python 3.13 x64 virtual environment. Choose a new -RuntimeRoot."
        }
        Invoke-OcrPython $runtimePython @('-I', '-m', 'pip', '--isolated', '--require-virtualenv',
            '--cache-dir', $pipCache, 'install', '--disable-pip-version-check',
            'torch==2.14.0', 'torchvision==0.29.0', 'transformers==5.17.0', 'pillow==13.0.0') 'Dependency installation failed.'
        $downloadCode = @'
from huggingface_hub import snapshot_download
from pathlib import Path
import json, sys
root=Path(sys.argv[1])
revision='bbd8cf8d21f256b3644b44cb860f3a7cecb93c30'
snapshot_download('xiaomi-research/Xiaomi-OCR-0',revision=revision,
    local_dir=root/'models/Xiaomi-OCR-0',cache_dir=root/'cache/huggingface/hub',
    allow_patterns=['*.json','*.jinja','*.safetensors','LICENSE*'])
(root/'qa/model-revision.json').write_text(json.dumps({'repo':'xiaomi-research/Xiaomi-OCR-0','revision':revision},indent=2),encoding='utf-8')
'@
        Invoke-OcrPython $runtimePython @('-I', '-c', $downloadCode, $runtimeDir) 'Model download failed. Rerun with the same directory to reuse downloaded files.'
    } finally {
        foreach ($name in $previous.Keys) {
            if ($null -eq $previous[$name]) {
                [System.Environment]::SetEnvironmentVariable($name, [NullString]::Value, 'Process')
            } else {
                [System.Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
            }
        }
    }
    Write-Output "Local Python: $runtimePython"
    Write-Output "Local model: $modelDir"
}

if (-not $IsWindows) { throw 'The PaperDesk OCR installer requires Windows.' }
Install-OcrRuntime $RuntimeRoot $PythonPath
