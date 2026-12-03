$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $projectRoot 'backend'
$frontendDir = Join-Path $projectRoot 'frontend'
$runDir = Join-Path $projectRoot '.localrun'
$venvPython = Join-Path $backendDir '.venv\Scripts\python.exe'

function Invoke-Checked {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed (exit $LASTEXITCODE): $Executable $($Arguments -join ' ')" }
}

function Test-LocalPort {
    param([int]$Port)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $connection = $client.ConnectAsync('127.0.0.1', $Port)
        return ($connection.Wait(750) -and $client.Connected)
    } catch { return $false }
    finally { $client.Dispose() }
}

function Wait-LocalUrl {
    param([string]$Url, [System.Diagnostics.Process]$Process, [int]$Attempts)
    for ($attempt = 0; $attempt -lt $Attempts; $attempt++) {
        $Process.Refresh()
        if ($Process.HasExited) { throw "Server exited before startup. Check logs in $runDir" }
        try {
            $response = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 3
            if ($response.StatusCode -eq 200) { return }
        } catch { }
        Start-Sleep -Seconds 1
    }
    throw "Timed out waiting for $Url. Check logs in $runDir"
}

Push-Location $projectRoot
try {
    New-Item -ItemType Directory -Path $runDir -Force | Out-Null
    foreach ($port in @(8000, 3000)) {
        if (Test-LocalPort -Port $port) {
            throw "Port $port is already in use. Close the application using it, then run this launcher again."
        }
    }

    $node = (Get-Command node.exe -ErrorAction Stop).Source
    $npm = (Get-Command npm.cmd -ErrorAction Stop).Source
    if (-not (Test-Path -LiteralPath $venvPython)) {
        $basePython = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'
        if (-not (Test-Path -LiteralPath $basePython)) {
            $basePython = (Get-Command python.exe -ErrorAction Stop).Source
        }
        Write-Host 'Creating the local Python environment...'
        Invoke-Checked -Executable $basePython -Arguments @('-m', 'venv', (Join-Path $backendDir '.venv'))
    }

    $requirements = Join-Path $backendDir 'requirements.txt'
    $pythonStamp = Join-Path $runDir 'python-requirements.sha256'
    $pythonHash = (Get-FileHash -LiteralPath $requirements -Algorithm SHA256).Hash
    if (-not (Test-Path -LiteralPath $pythonStamp) -or (Get-Content -LiteralPath $pythonStamp -Raw).Trim() -ne $pythonHash) {
        Write-Host 'Installing backend dependencies (first run may take several minutes)...'
        Invoke-Checked -Executable $venvPython -Arguments @('-m', 'ensurepip', '--upgrade')
        Invoke-Checked -Executable $venvPython -Arguments @('-m', 'pip', 'install', '-r', $requirements)
        Set-Content -LiteralPath $pythonStamp -Value $pythonHash
    }

    $nodeStamp = Join-Path $runDir 'node-lock.sha256'
    $nodeHash = (Get-FileHash -LiteralPath (Join-Path $frontendDir 'package-lock.json') -Algorithm SHA256).Hash
    $nextEntry = Join-Path $frontendDir 'node_modules\next\dist\bin\next'
    if (-not (Test-Path -LiteralPath $nextEntry) -or -not (Test-Path -LiteralPath $nodeStamp) -or (Get-Content -LiteralPath $nodeStamp -Raw).Trim() -ne $nodeHash) {
        Write-Host 'Installing frontend dependencies...'
        Push-Location $frontendDir
        try { Invoke-Checked -Executable $npm -Arguments @('ci', '--no-audit', '--no-fund') }
        finally { Pop-Location }
        Set-Content -LiteralPath $nodeStamp -Value $nodeHash
    }

    Write-Host 'Migrating the database and loading demo listings (existing data is preserved)...'
    # Keep the local preview on its own persistent SQLite database. This applies
    # only to child processes launched here and does not modify the .env files.
    $localDatabase = (Join-Path $backendDir 'propwise.db').Replace('\', '/')
    $env:DATABASE_URL = "sqlite:///$localDatabase"
    $env:APP_ENV = 'development'
    Push-Location $backendDir
    try {
        Invoke-Checked -Executable $venvPython -Arguments @('-m', 'alembic', 'upgrade', 'head')
        Invoke-Checked -Executable $venvPython -Arguments @('scripts/seed_db.py')
    } finally { Pop-Location }

    $backendProcess = Start-Process -FilePath $venvPython -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000') -WorkingDirectory $backendDir -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runDir 'backend.stdout.log') -RedirectStandardError (Join-Path $runDir 'backend.stderr.log')
    $env:NEXT_PUBLIC_API_BASE_URL = 'http://127.0.0.1:8000'
    $env:NEXT_TELEMETRY_DISABLED = '1'
    $frontendProcess = Start-Process -FilePath $node -ArgumentList @('node_modules/next/dist/bin/next', 'dev', '--hostname', '127.0.0.1', '-p', '3000') -WorkingDirectory $frontendDir -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runDir 'frontend.stdout.log') -RedirectStandardError (Join-Path $runDir 'frontend.stderr.log')

    Write-Host 'Waiting for the local servers...'
    Wait-LocalUrl -Url 'http://127.0.0.1:8000/api/v1/health' -Process $backendProcess -Attempts 30
    Wait-LocalUrl -Url 'http://127.0.0.1:3000' -Process $frontendProcess -Attempts 60
    Write-Host 'PropWise is running at http://localhost:3000'
    Write-Host "Logs: $runDir"
    Write-Host "Server process IDs: backend=$($backendProcess.Id), frontend=$($frontendProcess.Id)"
    Start-Process 'http://localhost:3000'
} catch {
    # Clean up only processes started by this launch, never unrelated listeners.
    foreach ($started in @($frontendProcess, $backendProcess)) {
        if ($null -ne $started) {
            $started.Refresh()
            if (-not $started.HasExited) { $started.Kill() }
        }
    }
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
} finally { Pop-Location }
