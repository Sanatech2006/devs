$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    Write-Host "========================================================" -ForegroundColor Cyan
    Write-Host "  Starting DEVS - Digital Examination Valuation System" -ForegroundColor Cyan
    Write-Host "========================================================" -ForegroundColor Cyan
    Write-Host "Starting Django server at http://127.0.0.1:8000/ ..." -ForegroundColor Green
    Write-Host "`nOpen your browser at: http://127.0.0.1:8000/`n" -ForegroundColor Cyan
    Write-Host "Press Ctrl+C to stop the application." -ForegroundColor Gray

    python manage.py runserver 127.0.0.1:8000
} finally {
    Pop-Location
}
