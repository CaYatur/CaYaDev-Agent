# Tilvar - tek komutla baslatma (PowerShell)
# Kullanim: powershell -ExecutionPolicy Bypass -File .\start.ps1 [--demo]
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path .venv\Scripts\python.exe)) {
  Write-Host '[Tilvar] Sanal ortam olusturuluyor...'
  if (Get-Command py -ErrorAction SilentlyContinue) { py -3 -m venv .venv } else { python -m venv .venv }
}
Write-Host '[Tilvar] Bagimliliklar kontrol ediliyor...'
& .venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt
if (-not (Test-Path config.yaml)) { Copy-Item config.example.yaml config.yaml }
& .venv\Scripts\python.exe -m tilvar @args
