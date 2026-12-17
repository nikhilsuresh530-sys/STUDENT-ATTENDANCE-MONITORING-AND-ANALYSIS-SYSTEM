@echo off
cd /d "%~dp0"
echo Starting Student Attendance Monitoring & Analysis Website...
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8000"
".venv\Scripts\python.exe" run_web.py
pause
