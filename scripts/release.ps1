# Compila el instalador y lo deja en "release", listo para subirlo a GitHub.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

npm run tauri build -- --ci
if ($LASTEXITCODE -ne 0) { throw 'La compilación falló.' }

$version = (Get-Content 'src-tauri\tauri.conf.json' -Raw -Encoding utf8 | ConvertFrom-Json).version
$target = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'C:\dev\meisplayer-target' }
$built = Join-Path $target "release\bundle\nsis\MeisPlayer_${version}_x64-setup.exe"
# Nombre fijo: lo usan el QR de la web y el actualizador. En "release" también está la APK: no se vacía.
$out = Join-Path $root 'release'
New-Item -ItemType Directory -Force $out | Out-Null
Copy-Item $built (Join-Path $out 'MeisPlayer-setup.exe') -Force

& (Join-Path $PSScriptRoot 'measure-size.ps1')
Write-Host "Sube este archivo a la publicación de GitHub con etiqueta V${version}: $out"
