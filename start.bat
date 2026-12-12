@echo off
REM Tilvar - tek komutla baslatma (Windows)
setlocal
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
if not exist .venv\Scripts\python.exe (
  echo [Tilvar] Sanal ortam olusturuluyor...
  %PY% -m venv .venv || (echo Python 3.11+ bulunamadi. https://www.python.org/downloads/ & pause & exit /b 1)
)
echo [Tilvar] Bagimliliklar kontrol ediliyor...
.venv\Scripts\python.exe -m pip install -q --disable-pip-version-check -r requirements.txt || (echo Bagimliliklar kurulamadi. & pause & exit /b 1)
if not exist config.yaml copy config.example.yaml config.yaml >nul
.venv\Scripts\python.exe -m tilvar %*
endlocal
