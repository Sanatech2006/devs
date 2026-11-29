Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  Starting DEVS - Digital Examination Valuation System" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

Write-Host "Starting Django server at http://127.0.0.1:8000/ ..." -ForegroundColor Green
Write-Host "`nOpen your browser at: http://127.0.0.1:8000/`n" -ForegroundColor Cyan
Write-Host "Default Logins:" -ForegroundColor White
Write-Host "  Admin:    admin / admin123" -ForegroundColor Yellow
Write-Host "  Examiner: examiner1 / exam123" -ForegroundColor Yellow
Write-Host "`nPress Ctrl+C to stop the application." -ForegroundColor Gray

python manage.py runserver 127.0.0.1:8000
