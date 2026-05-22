$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$releaseDir = Join-Path $root 'release_source'
$stagingRoot = Join-Path $releaseDir '_staging'
$stagingDir = Join-Path $stagingRoot 'jd_scraper'
$timestamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$zipPath = Join-Path $releaseDir "jd_scraper_mac_source_$timestamp.zip"

$includeFiles = @(
    'gui.py',
    'main.py',
    'requirements.txt',
    'README.md',
    'README_MAC.md',
    'install_mac.command',
    'run_mac.command'
)

if (Test-Path -LiteralPath $stagingRoot) {
    Remove-Item -LiteralPath $stagingRoot -Recurse -Force
}
New-Item -ItemType Directory -Path $stagingDir -Force | Out-Null

foreach ($file in $includeFiles) {
    $source = Join-Path $root $file
    if (Test-Path -LiteralPath $source) {
        Copy-Item -LiteralPath $source -Destination $stagingDir -Force
    }
}

$srcDir = Join-Path $root 'src'
if (Test-Path -LiteralPath $srcDir) {
    $targetSrc = Join-Path $stagingDir 'src'
    New-Item -ItemType Directory -Path $targetSrc -Force | Out-Null
    Get-ChildItem -LiteralPath $srcDir -Recurse -File |
        Where-Object {
            $_.FullName -notmatch '[\\/]__pycache__[\\/]' -and
            $_.Extension -ne '.pyc'
        } |
        ForEach-Object {
            $relative = $_.FullName.Substring($srcDir.Length + 1)
            $destination = Join-Path $targetSrc $relative
            $destinationDir = Split-Path -Parent $destination
            if (-not (Test-Path -LiteralPath $destinationDir)) {
                New-Item -ItemType Directory -Path $destinationDir -Force | Out-Null
            }
            Copy-Item -LiteralPath $_.FullName -Destination $destination -Force
        }
}

if (Test-Path -LiteralPath $zipPath) {
    Remove-Item -LiteralPath $zipPath -Force
}

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$fs = [System.IO.File]::Open($zipPath, [System.IO.FileMode]::CreateNew)
$archive = New-Object System.IO.Compression.ZipArchive($fs, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    Get-ChildItem -LiteralPath $stagingDir -Recurse -File | ForEach-Object {
        $relative = $_.FullName.Substring($stagingDir.Length + 1).Replace('\', '/')
        $entry = $archive.CreateEntry("jd_scraper/$relative")
        if ($_.Name.EndsWith('.command')) {
            $entry.ExternalAttributes = 493 -shl 16
        }

        $inputStream = [System.IO.File]::OpenRead($_.FullName)
        $outputStream = $entry.Open()
        try {
            $inputStream.CopyTo($outputStream)
        }
        finally {
            $outputStream.Dispose()
            $inputStream.Dispose()
        }
    }
}
finally {
    $archive.Dispose()
    $fs.Dispose()
}

Remove-Item -LiteralPath $stagingRoot -Recurse -Force

Write-Host ''
Write-Host '已生成:'
Write-Host "  $zipPath"
Write-Host ''
Write-Host '请把这个 zip 发给 Mac 用户。'
Write-Host ''
