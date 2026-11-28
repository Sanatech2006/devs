@echo off
title DEVS - Digital Examination Valuation System
echo ========================================================
echo   Starting DEVS - Digital Examination Valuation System
echo ========================================================

REM Start PostgreSQL server on port 5433
echo [1/2] Starting PostgreSQL server on port 5433...
start /B "" "C:\Program Files\PostgreSQL\18\bin\postgres.exe" -D "%~dp0pgdata"

REM Wait 2 seconds for Postgres to bind
timeout /t 2 /nobreak > nul

REM Start Django development server
echo [2/2] Starting Django server at http://127.0.0.1:8000/ ...
echo.
echo Application will be accessible at:
echo   --^> http://127.0.0.1:8000/
echo.
echo Press Ctrl+C in this window to stop the server.
echo ========================================================
python manage.py runserver 127.0.0.1:8000
pause
