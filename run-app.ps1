#!/usr/bin/env pwsh
# Full setup and run script for Vision RPA dashboard
# Fixed variables (no \ escaping needed in PS1 file)
# Usage: .\run-app.ps1

\$ErrorActionPreference = 'Stop'
\$venvPath = '.venv'
\$requirements = 'requirements.txt'
\$assetsScript = 'scripts/generate_demo_assets.py'
\$mainScript = 'main.py'
\$serverUrl = 'http://127.0.0.1:8000'
\$logOut = 'artifacts/server.out.log'
\$logErr = 'artifacts/server.err.log'

Write-Host '=== Vision RPA - Complete Setup and Launch ===' -ForegroundColor Green

# Step 1: Check/create virtualenv
if (-not (Test-Path \$venvPath)) {
    Write-Host '1. Creating virtual environment...' -ForegroundColor Yellow
    python -m venv \$venvPath
    Write-Host '.venv created!' -ForegroundColor Green
} else {
    Write-Host '1. Virtual environment exists.' -ForegroundColor Cyan
}

# Step 2: Get venv python
\$pythonExe = Join-Path \$venvPath 'Scripts' 'python.exe'

# Step 3: Install dependencies
Write-Host '2. Installing/Updating dependencies...' -ForegroundColor Yellow
& \$pythonExe -m pip install --upgrade pip
& \$pythonExe -m pip install -r \$requirements

Write-Host 'Dependencies OK.' -ForegroundColor Green

# Step 4: Generate demo assets
Write-Host '3. Generating demo assets...' -ForegroundColor Yellow
& \$pythonExe \$assetsScript

Write-Host 'Demo assets OK.' -ForegroundColor Green

# Step 5: Start server
Write-Host '4. Starting server on port 8000...' -ForegroundColor Yellow

# Simple launch in new window
Start-Process powershell -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-Command', "& { . '.venv/Scripts/Activate.ps1'; python main.py }"

Write-Host 'Server launched in new terminal!' -ForegroundColor Green

# Step 6: Open browser
Start-Sleep 5
Write-Host '5. Opening browser...' -ForegroundColor Cyan
Start \$serverUrl

Write-Host "`nSUCCESS: App ready at \$serverUrl" -ForegroundColor Green
Write-Host 'Use demo_input.csv from examples/ for testing.' -ForegroundColor Cyan
Read-Host 'Press Enter to close launcher'


