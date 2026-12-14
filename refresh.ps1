Set-Location $PSScriptRoot
$env:PYTHONPATH = "src"
$bin = ".pg-tools/node_modules/@embedded-postgres/windows-x64/native/bin"
if ((Test-Path .pg-pass) -and (Test-Path "$bin/pg_ctl.exe")) {
    & "$bin/pg_ctl.exe" -D .pg-local status
    if ($LASTEXITCODE -ne 0) {
        & "$bin/pg_ctl.exe" -D .pg-local -l .pg-log -o "-h 127.0.0.1 -p 55439" start
    }
    if ($LASTEXITCODE -eq 0) {
        $env:DATABASE_URL = "postgresql://portfolio:$(Get-Content .pg-pass)@127.0.0.1:55439/postgres"
    }
}
if ((Test-Path .pg-pass) -and !$env:DATABASE_URL) {
    throw "PostgreSQL indisponible"
}
python refresh_catalog.py @args
if ($LASTEXITCODE -ne 0) { throw "Actualisation interrompue" }
