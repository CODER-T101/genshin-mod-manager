@echo off
rem Same as Manager.bat but keeps a console open so you can read errors.
cd /d "%~dp0"
echo Running from: %CD%
where py >nul 2>nul && (py -3 Manager_GUI.pyw) || (python Manager_GUI.pyw)
echo.
echo Exit code: %errorlevel%
pause
