Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  Starting DEVS - Digital Examination Valuation System" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

# 1. Start PostgreSQL
Write-Host "[1/2] Starting PostgreSQL server on port 5433..." -ForegroundColor Yellow
$pgProc = Start-Process -FilePath "C:\Program Files\PostgreSQL\18\bin\postgres.exe" -ArgumentList "-D `"$PSScriptRoot\pgdata`"" -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 2

# 2. Start Django
Write-Host "[2/2] Starting Django server at http://127.0.0.1:8000/ ..." -ForegroundColor Green
Write-Host "`nOpen your browser at: http://127.0.0.1:8000/`n" -ForegroundColor Cyan
Write-Host "Default Logins:" -ForegroundColor White
Write-Host "  Admin:    admin / admin123" -ForegroundColor Yellow
Write-Host "  Examiner: examiner1 / exam123" -ForegroundColor Yellow
Write-Host "`nPress Ctrl+C to stop the application." -ForegroundColor Gray

try {
    python manage.py runserver 127.0.0.1:8000
} finally {
    if ($pgProc -and -not $pgProc.HasExited) {
        Stop-Process -Id $pgProc.Id -Force -ErrorAction SilentlyContinue
    }
}
