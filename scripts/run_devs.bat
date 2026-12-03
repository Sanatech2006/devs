@echo off
title DEVS - Digital Examination Valuation System
pushd "%~dp0\.."
echo ========================================================
echo   Starting DEVS - Digital Examination Valuation System
echo ========================================================
echo.
echo Application will be accessible at:
echo   --^> http://127.0.0.1:8000/
echo.
echo Press Ctrl+C in this window to stop the server.
echo ========================================================
python manage.py runserver 127.0.0.1:8000
popd
pause
