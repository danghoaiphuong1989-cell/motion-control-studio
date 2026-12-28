@echo off
chcp 65001 >nul
cd /d "%~dp0..\.."
where python >nul 2>nul
if not errorlevel 1 (
  python -m pip install "playwright>=1.49,<2"
) else (
  py -m pip install "playwright>=1.49,<2"
)
if errorlevel 1 (
  echo Cai dat that bai. Kiem tra Python va ket noi mang.
  pause
  exit /b 1
)
echo Da cai Playwright. Can Chrome hoac Edge tren may.
echo Neu khong co Chrome/Edge: python -m playwright install chromium
pause
