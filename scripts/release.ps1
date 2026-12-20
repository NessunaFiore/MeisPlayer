# Compila el instalador y lo deja en "release", listo para subirlo a GitHub.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

npm run tauri build -- --ci
if ($LASTEXITCODE -ne 0) { throw 'La compilación falló.' }

$version = (Get-Content 'src-tauri\tauri.conf.json' -Raw -Encoding utf8 | ConvertFrom-Json).version
$target = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'C:\dev\meisplayer-target' }
$built = Join-Path $target "release\bundle\nsis\MeisPlayer_${version}_x64-setup.exe"
# El actualizador baja el primer .exe de la última publicación que diga "setup".
$out = Join-Path $root 'release'
New-Item -ItemType Directory -Force $out | Out-Null
Remove-Item (Join-Path $out '*') -Force
Copy-Item $built (Join-Path $out "MeisPlayer-$version-setup.exe") -Force

& (Join-Path $PSScriptRoot 'measure-size.ps1')
Write-Host "Sube este archivo a la publicación de GitHub con etiqueta V${version}: $out"
