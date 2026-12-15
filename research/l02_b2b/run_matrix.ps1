# Windows development registration, one explicit node per reservation. Never resume or retry.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Resolve-Path "$PSScriptRoot/../..")
function Invoke-BoundedRoofPhase([string]$Phase, [string[]]$TailArgs) {
    py -3.13 -B scripts/development_autonomous.py l02-b2b --worktree-id l02-b2b $Phase @TailArgs
    if ($LASTEXITCODE -ne 0) { throw "Inspect $Phase without repeating a cell" }
}
Invoke-BoundedRoofPhase 'freeze'
Invoke-BoundedRoofPhase 'synthetic'
Invoke-BoundedRoofPhase 'preflight'
$registration = Get-Content -Raw -LiteralPath "$PSScriptRoot/contract.json" | ConvertFrom-Json
foreach ($cell in $registration.cases) {
    Invoke-BoundedRoofPhase 'case' @('--nodeid',$cell.nodeid,'--reason',"Scordelis-Lo $($cell.id) signed deflections and recovery at facet junctions")
}
Invoke-BoundedRoofPhase 'close'
