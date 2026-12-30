# Builds dist\FocusLock.exe (needs PyInstaller).
Set-Location $PSScriptRoot
python -m PyInstaller --onefile --noconsole --name FocusLock --add-data "config.json;." --noconfirm focus_lock.py
