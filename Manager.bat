@echo off
setlocal
rem Gamer Mod Manager launcher - works from any folder, no paths to edit.
cd /d "%~dp0"

set "PYW="
where pyw >nul 2>nul && set "PYW=pyw -3"
if not defined PYW (where pythonw >nul 2>nul && set "PYW=pythonw")
if not defined PYW (
    mshta "javascript:alert('Python 3.10 or newer was not found.\n\nInstall it from python.org and tick \"Add Python to PATH\".');close();"
    exit /b 1
)
if not exist "Manager_GUI.pyw" (
    mshta "javascript:alert('Manager_GUI.pyw not found next to this file.');close();"
    exit /b 1
)

start "" %PYW% "%~dp0Manager_GUI.pyw"
exit /b 0
