# Compila la beta de PC y la deja en "beta". No toca "release" ni los datos de la version normal.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

npm run tauri build -- --ci --config src-tauri/tauri.beta.conf.json
if ($LASTEXITCODE -ne 0) { throw 'Fallo la compilacion de la beta.' }

$version = (Get-Content 'src-tauri\tauri.conf.json' -Raw -Encoding utf8 | ConvertFrom-Json).version
$target = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'C:\dev\meisplayer-target' }
$built = Join-Path $target "release\bundle\nsis\MeisPlayer Beta_${version}_x64-setup.exe"
$out = Join-Path $root 'beta'
New-Item -ItemType Directory -Force $out | Out-Null
Copy-Item $built (Join-Path $out 'MeisPlayer-Beta-setup.exe') -Force
Write-Host "Beta lista en $out. No se publica en GitHub."
