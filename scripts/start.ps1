$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

docker build -t pm-app .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

docker run --rm --name pm-app -p 8000:8000 --env-file .env `
    -e DATABASE_URL=sqlite:////app/data/pm.db `
    -v pm-data:/app/data `
    pm-app
