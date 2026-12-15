# Windows development registration, one explicit node per reservation. Never resume or retry.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Resolve-Path "$PSScriptRoot/../..")
function Invoke-BoundedTwistPhase([string]$Phase, [string[]]$TailArgs) {
    py -3.13 -B scripts/development_autonomous.py l02-b4 --worktree-id l02-b4 $Phase @TailArgs
    if ($LASTEXITCODE -ne 0) { throw "Inspect $Phase without repeating a cell" }
}
Invoke-BoundedTwistPhase 'freeze'
Invoke-BoundedTwistPhase 'synthetic'
Invoke-BoundedTwistPhase 'preflight'
$registration = Get-Content -Raw -LiteralPath "$PSScriptRoot/contract.json" | ConvertFrom-Json
foreach ($cell in $registration.cases) {
    Invoke-BoundedTwistPhase 'case' @('--nodeid',$cell.nodeid,'--reason',"Twisted Beam $($cell.id) warping and linear response at mid-edge")
}
Invoke-BoundedTwistPhase 'close'
