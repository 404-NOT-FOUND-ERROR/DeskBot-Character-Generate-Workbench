# Render from a verified Blender assembly, resuming only matching frame sets.
[CmdletBinding()]
param(
    [ValidatePattern('^[a-z][a-z0-9_-]*$')][string]$CaseName='rain-09',
    [ValidateRange(400,2048)][int]$Size=1008,
    [ValidateRange(2,96)][int]$Samples=12
)
$ErrorActionPreference='Stop'
Push-Location -LiteralPath (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
try {
    $job="jobs/$CaseName"
    $tag=(Get-Content -LiteralPath "$job/measured.json" -Encoding utf8 -Raw | ConvertFrom-Json).run
    if($tag -notmatch '^v[0-9]+$' -or $Size%2 -ne 0){throw 'Revision or video size invalid'}
    $result=Get-Content -LiteralPath "$job/result.json" -Encoding utf8 -Raw | ConvertFrom-Json
    $infile="runs/$CaseName-fit/four/shell"
    if(-not $result.rendered -or $result.job -ne $CaseName -or $result.folder.Replace('\','/') -ne $infile){throw 'The selected job must be a verified four-view fit'}
    $blender=(Get-Content -LiteralPath 'config/local.json' -Encoding utf8 -Raw | ConvertFrom-Json).blender
    $out="drawing/07/$tag"
    $frames="$out/motion"
    $dst="$job/assembly.mp4"
    $audit=Get-Content -LiteralPath "$infile/scene_check.json" -Encoding utf8 -Raw | ConvertFrom-Json
    if(-not $audit.alignment_ok -or (Get-FileHash -LiteralPath "$infile/assembly.blend" -Algorithm SHA256).Hash -ne $audit.assembly_sha256){throw 'Unverified Blender project'}
    & $blender -b "$infile/assembly.blend" --disable-autoexec -t 6 --python-exit-code 1 -P tools/motion.py -- $frames frames $Size $Samples --gpu *> "$out/frames.log"
    $exitCode=$LASTEXITCODE
    Get-Content -LiteralPath "$out/frames.log" -Encoding utf8 -Tail 6
    if($exitCode -ne 0){throw "Render failed ($exitCode)"}
    & $blender -b --factory-startup --disable-autoexec -t 6 --python-exit-code 1 -P tools/encode_motion.py -- $frames $dst *> "$out/encode.log"
    $exitCode=$LASTEXITCODE
    Get-Content -LiteralPath "$out/encode.log" -Encoding utf8 -Tail 5
    if($exitCode -ne 0){throw "Encoding failed ($exitCode)"}
    Get-Item -LiteralPath $dst | Select-Object FullName,Length
} finally {
    Pop-Location
}
