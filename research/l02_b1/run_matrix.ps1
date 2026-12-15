# Dispatch individual, exact nodeids, sequentially. An existing receipt is never a new command.
[CmdletBinding()]
param([string[]] $Only = @())
$ErrorActionPreference = 'Stop'
$root = 'E:\qf_l02_b1_20261215\campaign'
$manifest = Get-Content -LiteralPath (Join-Path $root 'manifest.json') -Raw | ConvertFrom-Json
foreach ($cell in $manifest.cases) {
    if ($Only.Count -gt 0 -and $cell.id -notin $Only) { continue }
    $folder = Join-Path $root $cell.id
    if (Test-Path -LiteralPath (Join-Path $folder 'receipt.json')) { continue }
    if (Test-Path -LiteralPath $folder) { throw "Outstanding reservation for $($cell.id). No retry." }
    $why = "Flat shells L02-B1 $($cell.id) against frozen analytical and equilibrium criteria"
    & python -B scripts/development_autonomous.py l02-b1 case --worktree-id l02-b1 --nodeid $cell.nodeid --reason $why
    if ($LASTEXITCODE -ne 0) { throw "Inspect $($cell.id) and preserve its reservation." }
}
