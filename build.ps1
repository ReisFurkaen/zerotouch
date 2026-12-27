$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = '.\.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) {
    py -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 environment creation failed' }
}
& $python -m pip install -r requirements-lock.txt 'PyInstaller>=6.1,<7'
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
& $python 'packaging\build_release.py'
if ($LASTEXITCODE -ne 0) { throw "Release build failed ($LASTEXITCODE)" }
