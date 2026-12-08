$ErrorActionPreference = "Stop"
Push-Location (Join-Path $PSScriptRoot "frontend")
try {
    if (-not (Test-Path "node_modules")) {
        throw "Frontend dependencies missing. Run npm ci in frontend first."
    }
    & npm.cmd run dev
    if ($LASTEXITCODE -ne 0) { throw "Frontend exited with an error." }
}
finally {
    Pop-Location
}
