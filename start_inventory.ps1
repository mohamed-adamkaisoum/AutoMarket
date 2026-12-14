$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$proc = Start-Process -FilePath (Get-Command pwsh).Source -ArgumentList "-NoProfile","-File","run_inventory.ps1" -WindowStyle Hidden -WorkingDirectory $PSScriptRoot -RedirectStandardOutput "$PSScriptRoot/data/job-$stamp.log" -RedirectStandardError "$PSScriptRoot/data/job-$stamp.err.log" -PassThru
Write-Output "Collecte demandée, processus $($proc.Id)"
