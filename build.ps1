param(
    [string]$ReleaseDirectory = (Join-Path $PSScriptRoot 'releases'),
    [string]$PythonExecutable = 'python',
    [switch]$UseExistingEnvironment
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$releaseVersion = (Get-Content -LiteralPath VERSION -Raw).Trim()
if ($releaseVersion -notmatch '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$') {
    throw 'VERSION must be a three-part version such as 0.3.1.'
}
if (Test-Path -LiteralPath (Join-Path $ReleaseDirectory $releaseVersion)) {
    throw "Release $releaseVersion already exists. Increase VERSION instead of overwriting it."
}
& $PythonExecutable -c 'import platform, sys; sys.exit(0 if sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 14, 7) and sys.platform == "win32" and sys.maxsize > 2**32 and platform.machine().lower() == "amd64" else 1)'
if ($LASTEXITCODE -ne 0) { throw 'The release inventory requires CPython 3.14.7 for Windows x64.' }
if ($UseExistingEnvironment) {
    $buildPython = $PythonExecutable
    & $buildPython -c 'import importlib.metadata as m,pathlib; pins=pathlib.Path("source/requirements.txt").read_text().splitlines()+["pyinstaller==6.22.3"]; assert all(m.version(n)==v for n,v in (p.split("==") for p in pins if p.strip())), "Build dependency version mismatch"'
    if ($LASTEXITCODE -ne 0) { throw 'Existing environment does not match pinned dependencies.' }
} else {
    & $PythonExecutable -m venv .build-env
    if ($LASTEXITCODE -ne 0) { throw 'Python virtual environment setup failed.' }
    $buildPython = Join-Path $PSScriptRoot '.build-env/Scripts/python.exe'
    & $buildPython -m pip install -r source/requirements.txt pyinstaller==6.22.3
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
$tkJson = & $buildPython source/build_runtime.py
if ($LASTEXITCODE -ne 0) { throw 'Tcl/Tk runtime preparation failed.' }
$tkPaths = $tkJson | ConvertFrom-Json
& $buildPython -m PyInstaller --noconfirm --distpath .build/bootstrap --workpath .build/bootstrap-work Bootstrap.spec
if ($LASTEXITCODE -ne 0) { throw 'Stable launcher build failed.' }
& $buildPython -m PyInstaller --noconfirm --distpath .build/app --workpath .build/pyinstaller PaperDesk.spec
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
$smokeReport = Join-Path $PSScriptRoot '.build/app-smoke.json'
& $buildPython -c 'import json,subprocess,sys; p=subprocess.run([sys.argv[1],"--smoke-test",sys.argv[2]],timeout=90,creationflags=subprocess.CREATE_NO_WINDOW); assert p.returncode==0; d=json.load(open(sys.argv[2],encoding="utf-8")); assert d["status"]=="pass" and d["frozen"] and d["version"]==sys.argv[3]' (Join-Path $PSScriptRoot '.build/app/PaperDesk/PaperDesk.exe') $smokeReport $releaseVersion
if ($LASTEXITCODE -ne 0) { throw 'Packaged application smoke test failed.' }
& $buildPython release.py --app-dir .build/app/PaperDesk --output-dir $ReleaseDirectory
if ($LASTEXITCODE -ne 0) { throw 'Release packaging failed.' }
$releaseFolder = (Resolve-Path (Join-Path $ReleaseDirectory $releaseVersion)).Path
$savedBuildEnvironment = @{}
foreach ($name in @('TCL_LIBRARY','TK_LIBRARY','PAPERDESK_INSTALL_PACKAGE')) {
    $savedBuildEnvironment[$name] = [Environment]::GetEnvironmentVariable($name,'Process')
}
try {
    $env:TCL_LIBRARY = $tkPaths.TCL_LIBRARY
    $env:TK_LIBRARY = $tkPaths.TK_LIBRARY
    $env:PAPERDESK_INSTALL_PACKAGE = Join-Path $releaseFolder "PaperDesk-$releaseVersion-windows-x64-portable.zip"
    & $buildPython -m PyInstaller --noconfirm --distpath .build/setup --workpath .build/setup-work Installer.spec
    if ($LASTEXITCODE -ne 0) { throw 'Baseline installer build failed.' }
    $setupName = "PaperDesk-$releaseVersion-Setup.exe"
    $setupTarget = Join-Path $releaseFolder $setupName
    if (Test-Path -LiteralPath $setupTarget) { throw 'Installer already exists; refusing overwrite.' }
    Copy-Item -LiteralPath (Join-Path '.build/setup' $setupName) -Destination $setupTarget
    $setupHash = (Get-FileHash -LiteralPath $setupTarget -Algorithm SHA256).Hash.ToLowerInvariant()
    Add-Content -LiteralPath (Join-Path $releaseFolder 'SHA256SUMS.txt') -Value "$setupHash  $setupName" -Encoding utf8
    & $buildPython -c 'import json,subprocess,sys; p=subprocess.run([sys.argv[1],"--smoke-test",sys.argv[2]],timeout=90,creationflags=subprocess.CREATE_NO_WINDOW); assert p.returncode==0; d=json.load(open(sys.argv[2],encoding="utf-8")); assert d["ok"] and not d["installed"] and d["version"]==sys.argv[3]' $setupTarget (Join-Path $PSScriptRoot '.build/setup-smoke.json') $releaseVersion
    if ($LASTEXITCODE -ne 0) { throw 'Packaged installer smoke test failed.' }
} finally {
    foreach ($name in $savedBuildEnvironment.Keys) {
        if ($null -eq $savedBuildEnvironment[$name]) {
            Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
        } else {
            [Environment]::SetEnvironmentVariable($name,$savedBuildEnvironment[$name],'Process')
        }
    }
}
