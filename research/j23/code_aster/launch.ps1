#Requires -Version 7.3
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Case,
    [Parameter(Mandatory)][string]$Results,
    [ValidateSet('preflight', 'transient')][string]$Mode = 'preflight',
    [string]$ContainerName,
    [switch]$MaskActivationForTest
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandArgumentPassing = 'Standard'
$PSNativeCommandUseErrorActionPreference = $false

if ($Mode -eq 'transient' -and (-not $ContainerName -or $MaskActivationForTest)) {
    throw 'Transient mode requires a container name for supervision and the production activation.'
}

$caseDir = (Get-Item -LiteralPath $Case).FullName
$resultsDir = (Get-Item -LiteralPath $Results).FullName
if (-not (Test-Path -LiteralPath $caseDir -PathType Container) -or
    -not (Test-Path -LiteralPath $resultsDir -PathType Container)) {
    throw 'Case and Results must be existing directories.'
}
$entrypoint = Join-Path $PSScriptRoot 'launch.sh'
$image = 'simvia/code_aster@sha256:4629a21a109309bb97fbdc27d750445cc869e151e2e2ed6290f69539614e4435'

$dockerArgs = @(
    'run', '--pull=never', '--network=none', '--cpus=1',
    '--memory=4096m', '--memory-swap=4096m', '--pids-limit=256',
    '--mount', "type=bind,source=$caseDir,target=/case,readonly",
    '--mount', "type=bind,source=$resultsDir,target=/results",
    '--mount', "type=bind,source=$entrypoint,target=/j23-launch.sh,readonly",
    '--env', 'OMP_NUM_THREADS=1', '--env', 'OPENBLAS_NUM_THREADS=1',
    '--env', 'MKL_NUM_THREADS=1', '--env', 'TMPDIR=/results/tmp',
    '--entrypoint', '/bin/bash'
)
if ($Mode -eq 'preflight') {
    $dockerArgs += '--rm'
} else {
    $dockerArgs += @('--name', $ContainerName)
}
if ($MaskActivationForTest) {
    $dockerArgs += @('--tmpfs', '/opt')
}

& docker @dockerArgs $image '/j23-launch.sh' $Mode
exit $LASTEXITCODE
