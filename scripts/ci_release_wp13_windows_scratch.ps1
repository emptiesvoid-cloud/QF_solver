param([switch]$Cleanup, [switch]$Reference031)
$ErrorActionPreference = 'Stop'
$root = Join-Path (Resolve-Path -LiteralPath $env:RUNNER_TEMP).Path 'qf-release-wp13-mount'
$image = Join-Path $root 'wp13.vhd'
$receipt = Join-Path $env:RUNNER_TEMP 'qf-release-wp13-capacity.json'
if ($Cleanup) {
    if (Test-Path -LiteralPath $image -PathType Leaf) {
        $mounted = Get-DiskImage -ImagePath $image
        if ($mounted.Attached) { Dismount-DiskImage -ImagePath $image | Out-Null }
        Remove-Item -LiteralPath $image
    }
    exit 0
}

if ($Reference031) {
    $capacity = python -B "$PSScriptRoot/ci_031_serial.py" capacity
} else {
    $capacity = python -B -m scripts.ci_release_compatibility --capacity-mib
}
if ($LASTEXITCODE -ne 0 -or $capacity -notmatch '^[0-9]+$' -or
    [int]$capacity -lt 64 -or [int]$capacity -gt 512) {
    throw 'The signed Windows storage capacity was not obtained.'
}
if ($image.Contains('"') -or (Test-Path -LiteralPath $root)) { throw 'Unexpected scratch path.' }
New-Item -ItemType Directory -Path $root | Out-Null
try {
    $script = Join-Path $root 'create.txt'
    # Leave space for the fixed VHD footer within the signed byte ceiling.
    $size = [int]$capacity - 1
    @("create vdisk file=`"$image`" maximum=$size type=fixed", "select vdisk file=`"$image`"", 'attach vdisk') |
        Set-Content -LiteralPath $script -Encoding ascii
    & diskpart.exe /s $script | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'DiskPart could not attach the dedicated scratch image.' }
    $file = Get-Item -LiteralPath $image
    $disk = @(Get-DiskImage -ImagePath $image | Get-Disk)
    if ($file.Length -gt [int64]$capacity * 1MB -or $disk.Count -ne 1 -or
        $disk[0].IsBoot -or $disk[0].IsSystem -or $disk[0].PartitionStyle -ne 'RAW' -or
        $disk[0].Size -gt [int64]$capacity * 1MB) { throw 'The attached disk cannot be admitted as scratch.' }
    $partition = $disk[0] | Initialize-Disk -PartitionStyle MBR -PassThru |
        New-Partition -UseMaximumSize -AssignDriveLetter
    $volume = $partition | Format-Volume -FileSystem NTFS -NewFileSystemLabel QF030WP13 -Confirm:$false
    if (-not $volume.DriveLetter -or $volume.Size -gt [int64]$capacity * 1MB) {
        throw 'The formatted volume exceeds the signed scratch limit.'
    }
    $path = "$($volume.DriveLetter):/qf-wp13"
    New-Item -ItemType Directory -Path $path | Out-Null
    @{drive = [string]$volume.DriveLetter; size = $volume.Size; image_bytes = $file.Length} |
        ConvertTo-Json -Compress | Set-Content -LiteralPath $receipt -Encoding ascii
} catch {
    @{stop_reason = 'WINDOWS_SCRATCH_ADMISSION_FAILED'; error = $_.Exception.Message} |
        ConvertTo-Json -Compress | Set-Content -LiteralPath $receipt -Encoding ascii
    throw
}
