# Yerel derleme (Windows, PowerShell 5): powershell -ExecutionPolicy Bypass -File packaging\build.ps1 -Version 1.0.0
param([string]$Version = "1.0.0")
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path .venv-build\Scripts\python.exe)) { python -m venv .venv-build }
$py = ".venv-build\Scripts\python.exe"
& $py -m pip install -q --disable-pip-version-check -r requirements-desktop.txt
& $py packaging\make_version.py $Version
& $py -m PyInstaller packaging\cayadev-agent.spec --noconfirm --clean --distpath dist --workpath build
if ($LASTEXITCODE -ne 0) { throw "PyInstaller basarisiz" }
$pf86 = [Environment]::GetEnvironmentVariable('ProgramFiles(x86)')
$iscc = @((Join-Path $pf86 'Inno Setup 6\ISCC.exe'), (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe')) | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) { & $iscc "/DAppVersion=$Version" "/DNumVersion=$($Version.Split('-')[0])" packaging\installer.iss } else { Write-Warning "Inno Setup 6 bulunamadi; sadece dist\CaYaDev Agent olusturuldu." }
Compress-Archive -Path "dist\CaYaDev Agent" -DestinationPath "dist\CaYaDev-Agent-Portable-$Version.zip" -Force
Get-ChildItem dist -File | Format-Table Name, Length
