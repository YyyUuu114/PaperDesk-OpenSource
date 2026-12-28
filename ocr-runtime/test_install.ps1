#Requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ScratchRoot,
    [switch]$ProbeInstalledPython,
    [string]$ProbePythonPath
)
$ErrorActionPreference = 'Stop'

function Assert-That($Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Assert-Throws([scriptblock]$Operation, [string]$Expected) {
    try { & $Operation | Out-Null }
    catch {
        if ($_.Exception.Message -like "*$Expected*") { return }
        throw
    }
    throw "Expected failure matching '$Expected'."
}

$installer = Join-Path $PSScriptRoot 'install.ps1'
$tokens = $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($installer, [ref]$tokens, [ref]$errors)
Assert-That ($errors.Count -eq 0) "Installer syntax errors: $errors"
# Only load helper definitions, never the top-level installer invocation.
$definitions = $ast.EndBlock.Statements | Where-Object { $_ -is [System.Management.Automation.Language.FunctionDefinitionAst] }
. ([scriptblock]::Create(($definitions.Extent.Text -join "`n")))

if ($ProbeInstalledPython) {
    $existing = Find-OcrPython ''
    Assert-That ((Find-OcrPython $existing) -eq $existing) 'Explicit Python did not pass the same probe as discovered Python.'
    Write-Output 'Installed Python discovery and explicit executable probe passed (version only).'
} elseif ($ProbePythonPath) {
    Assert-That ([bool](Find-OcrPython $ProbePythonPath)) 'Explicit Python version probe failed.'
    Write-Output 'Installed Python explicit executable probe passed (version only).'
}

$scratch = [System.IO.Path]::GetFullPath((Join-Path $ScratchRoot ('mock-' + [guid]::NewGuid())))
[void][System.IO.Directory]::CreateDirectory($scratch)
$base = Join-Path $scratch 'base Python [fixture]\python.exe'
$wrong = Join-Path $scratch 'other Python\python.exe'
foreach ($path in $base, $wrong) {
    [void][System.IO.Directory]::CreateDirectory((Split-Path -LiteralPath $path))
    [System.IO.File]::WriteAllText($path, '')
}

$realDirectoryInit = ${function:Initialize-OcrDirectory}
$script:mockPreferD = $true
$script:mockDWritable = $true
$script:mockCalls = [System.Collections.Generic.List[object]]::new()
$script:mockInvalidVenv = $false
$script:mockFailPip = $false

function Test-OcrPreferredDrive { $script:mockPreferD }
function Initialize-OcrDirectory([string]$Path) {
    if ($Path -eq 'D:\PaperDesk-Runtime\Xiaomi-OCR-0') {
        if (-not $script:mockDWritable) { throw 'Simulated D: permission denial' }
        return
    }
    & $realDirectoryInit $Path
}

function Get-OcrPythonCandidates { $wrong; $base }
function Test-OcrPython([string]$Path, [switch]$VirtualEnv) {
    if ($VirtualEnv) { return -not $script:mockInvalidVenv }
    return $Path -eq $base
}

# Refuse any unrecognized command. This fake never executes a venv, pip, or download.
function Invoke-OcrPython([string]$Executable, [string[]]$Arguments, [string]$FailureMessage) {
    $script:mockCalls.Add(@{executable = $Executable; arguments = $Arguments; temp = $env:TEMP;
        tmp = $env:TMP; hf = $env:HF_HOME; xet = $env:HF_XET_CACHE; torch = $env:TORCH_HOME})
    if ($Arguments[2] -eq 'venv') {
        $fakeEnv = $Arguments[3]
        [void][System.IO.Directory]::CreateDirectory((Join-Path $fakeEnv 'Scripts'))
        [System.IO.File]::WriteAllText((Join-Path $fakeEnv 'Scripts\python.exe'), '')
        [System.IO.File]::WriteAllText((Join-Path $fakeEnv 'pyvenv.cfg'), '')
    } elseif ($Arguments[2] -eq 'pip') {
        if ($script:mockFailPip) { throw $FailureMessage }
    } elseif ($Arguments[1] -ne '-c' -or $Arguments[2] -notmatch 'snapshot_download') {
        throw 'Unexpected command in the simulated installer.'
    }
}

$previous = @{}
$envNames = 'LOCALAPPDATA', 'TEMP', 'TMP', 'PIP_CONFIG_FILE', 'HF_HOME', 'HF_HUB_CACHE', 'HF_XET_CACHE', 'TORCH_HOME', 'HF_HUB_DISABLE_TELEMETRY'
try {
    foreach ($name in $envNames) {
        $previous[$name] = [System.Environment]::GetEnvironmentVariable($name, 'Process')
        [System.Environment]::SetEnvironmentVariable($name, (Join-Path $scratch "original-$name"), 'Process')
    }
    [System.Environment]::SetEnvironmentVariable('HF_XET_CACHE', [NullString]::Value, 'Process')
    $expectedLocal = Join-Path $env:LOCALAPPDATA 'PaperDesk-Runtime\Xiaomi-OCR-0'

    Assert-That ((Find-OcrRuntimeDirectory '') -eq 'D:\PaperDesk-Runtime\Xiaomi-OCR-0') 'Usable D: was not preferred.'
    $script:mockDWritable = $false
    Assert-That ((Find-OcrRuntimeDirectory '') -eq $expectedLocal) 'Unwritable D: did not fall back to Local AppData.'
    $script:mockPreferD = $false
    Assert-That ((Find-OcrRuntimeDirectory '') -eq $expectedLocal) 'Absent D: did not fall back to Local AppData.'
    $blockedDir = Join-Path $scratch 'blocked directory'
    [System.IO.File]::WriteAllText($blockedDir, '')
    Assert-Throws { Find-OcrRuntimeDirectory $blockedDir } 'Cannot write to runtime directory'
    Write-Output 'Passed: D: priority, absent/unwritable D: fallback, unusable explicit directory.'

    Assert-That ((Find-OcrPython '') -eq $base) 'Discovery did not skip an incompatible Python.'
    Assert-That ((Find-OcrPython $base) -eq $base) 'Explicit executable with spaces and brackets did not resolve.'
    Assert-Throws { Find-OcrPython $wrong } 'Invalid -PythonPath'
    Write-Output 'Passed: executable selection, invalid explicit Python rejected without fallback.'

    $runtime = Join-Path $scratch 'OCR runtime [fixture]'
    $python = Join-Path $runtime 'env\Scripts\python.exe'
    $display = @(Install-OcrRuntime $runtime $base)
    Assert-That ($display -contains "Local Python: $python") 'Missing configuration path for the venv.'
    Assert-That ($display -contains "Local model: $(Join-Path $runtime 'models\Xiaomi-OCR-0')") 'Missing configuration path for the model.'
    Assert-That ($script:mockCalls.Count -eq 3) 'Expected one venv, one pip, and one snapshot call.'
    $venv, $pip, $download = $script:mockCalls
    Assert-That ($venv.executable -eq $base -and $pip.executable -eq $python -and $download.executable -eq $python) 'Install used the wrong interpreter.'
    foreach ($call in $script:mockCalls) {
        Assert-That (($call.temp -eq (Join-Path $runtime 'tmp')) -and ($call.tmp -eq $call.temp) -and
            ($call.hf -eq (Join-Path $runtime 'cache\huggingface')) -and
            ($call.xet -eq (Join-Path $runtime 'cache\huggingface\xet')) -and
            ($call.torch -eq (Join-Path $runtime 'cache\torch'))) 'Installer wrote outside runtime paths.'
    }
    foreach ($arg in 'torch==2.14.0', 'torchvision==0.29.0', 'transformers==5.17.0', 'pillow==13.0.0',
        '--require-virtualenv', (Join-Path $runtime 'pip-cache')) {
        Assert-That ($pip.arguments -contains $arg) "Missing pip constraint or isolation argument '$arg'."
    }
    Assert-That ($pip.arguments -notcontains '--upgrade') 'Installer now requests a dependency upgrade.'
    $code = $download.arguments[2]
    Assert-That ($code.Contains('bbd8cf8d21f256b3644b44cb860f3a7cecb93c30') -and
        $code.Contains('xiaomi-research/Xiaomi-OCR-0') -and $code.Contains("'LICENSE*'") -and
        $code.Contains("'*.safetensors'") -and $download.arguments[3] -eq $runtime) 'Incorrect model snapshot parameters.'
    Assert-That ($env:TEMP -eq (Join-Path $scratch 'original-TEMP') -and $null -eq $env:HF_XET_CACHE) 'Environment leaked after success.'
    Write-Output 'Passed: custom directory, virtual environment, pinned commands, paths and environment restoration.'

    $script:mockCalls.Clear()
    $script:mockFailPip = $true
    Assert-Throws { Install-OcrRuntime $runtime $base } 'Dependency installation failed'
    Assert-That ($script:mockCalls.Count -eq 1 -and $script:mockCalls[0].arguments[2] -eq 'pip') 'Rerun recreated the venv or continued after pip failed.'
    Assert-That ($env:TMP -eq (Join-Path $scratch 'original-TMP') -and $null -eq $env:HF_XET_CACHE) 'Environment leaked after failure.'

    $script:mockCalls.Clear()
    $script:mockInvalidVenv = $true
    Assert-Throws { Install-OcrRuntime $runtime $base } 'not a usable Python 3.13 x64 virtual environment'
    Assert-That ($script:mockCalls.Count -eq 0) 'Installer tried to install into an invalid existing environment.'
    Write-Output 'Passed: existing environment reuse, failure stops before snapshot, invalid venv rejected, environment restored.'
} finally {
    foreach ($name in $previous.Keys) {
        if ($null -eq $previous[$name]) {
            [System.Environment]::SetEnvironmentVariable($name, [NullString]::Value, 'Process')
        } else {
            [System.Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process')
        }
    }
}
