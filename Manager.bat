@echo off
REM Launch without console window using pythonw
start "" pythonw Manager_GUI.py

REM If pythonw doesn't work, try py launcher
if %errorlevel% neq 0 (
    start "" py -3.10 -m pythonw Manager_GUI.py
)