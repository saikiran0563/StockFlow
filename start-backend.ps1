$ErrorActionPreference = "Stop"
$previousDatabaseUrl = $env:DATABASE_URL
Push-Location (Join-Path $PSScriptRoot "backend")
try {
    $python = Join-Path (Get-Location) ".venv\Scripts\python.exe"
    if (-not (Test-Path $python)) {
        throw "Backend virtual environment missing. Follow README setup first."
    }

    $credential = Get-Credential -UserName "stockflow_user" -Message "Enter PostgreSQL password"
    if (-not $credential) {
        throw "Database credentials are required."
    }
    $password = [uri]::EscapeDataString($credential.GetNetworkCredential().Password)
    $env:DATABASE_URL = "postgresql+psycopg://stockflow_user:$($password)@localhost:5432/stockflow"
    Remove-Variable password, credential

    & $python -c "from app.db import engine; from sqlalchemy import text; assert engine.dialect.name == 'postgresql'; c=engine.connect(); assert tuple(c.execute(text('SELECT current_database(), current_user')).fetchone()) == ('stockflow', 'stockflow_user'); c.close(); print('PostgreSQL connection verified.')"
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL connection check failed." }

    & $python -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw "Database migration failed." }

    & $python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
    if ($LASTEXITCODE -ne 0) { throw "Backend exited with an error." }
}
finally {
    if ($null -eq $previousDatabaseUrl) {
        Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
    } else {
        $env:DATABASE_URL = $previousDatabaseUrl
    }
    Pop-Location
}
