$ErrorActionPreference = 'Stop'
$base = $PSScriptRoot
$mediaDir = Join-Path $base 'media'
$ocrDir = Join-Path $base 'ocr'
if (-not (Test-Path $ocrDir)) { New-Item -ItemType Directory -Force -Path $ocrDir | Out-Null }
$dirs = Get-ChildItem -Path $mediaDir -Directory | Sort-Object Name
$i = 0
foreach ($d in $dirs) {
    $i++
    $imgCount = (Get-ChildItem -Path $d.FullName -File -ErrorAction SilentlyContinue).Count
    if ($imgCount -eq 0) { continue }
    $out = Join-Path $ocrDir ($d.Name + '.txt')
    Write-Output "[$i/$($dirs.Count)] $($d.Name) ($imgCount imgs)"
    if (Test-Path $out) {
        $existing = Get-Content $out -Raw -Encoding UTF8
        if ($existing -match "===== .* =====") { Write-Output '  skip (done)'; continue }
    }
    & (Join-Path $base 'ocr_images.ps1') -Dir $d.FullName -OutFile $out
}
Write-Output 'ALL OCR DONE'
