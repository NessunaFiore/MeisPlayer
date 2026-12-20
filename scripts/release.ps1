# Compila y firma el instalador y deja en "release" lo que hay que subir a GitHub.
param([string]$Tag = 'V6.0')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

# La clave privada vive fuera del proyecto. Sin ella no se puede publicar otra actualización.
$key = Join-Path $env:USERPROFILE '.tauri\meisplayer.key'
if (-not (Test-Path $key)) { throw "Falta la clave de firma: $key" }
$env:TAURI_SIGNING_PRIVATE_KEY = Get-Content $key -Raw

npm run tauri build -- --ci
if ($LASTEXITCODE -ne 0) { throw 'La compilación falló.' }

$version = (Get-Content 'src-tauri\tauri.conf.json' -Raw -Encoding utf8 | ConvertFrom-Json).version
$target = if ($env:CARGO_TARGET_DIR) { $env:CARGO_TARGET_DIR } else { 'C:\dev\meisplayer-target' }
$nsis = Join-Path $target 'release\bundle\nsis'
$built = Join-Path $nsis "MeisPlayer_${version}_x64-setup.exe"
# La versión 5 descarga el primer .exe de la última publicación que diga "setup".
$name = "MeisPlayer-$version-setup.exe"
$out = Join-Path $root 'release'
New-Item -ItemType Directory -Force $out | Out-Null
Copy-Item $built (Join-Path $out $name) -Force

$manifest = [ordered]@{
    version   = $version
    pub_date  = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    platforms = @{ 'windows-x86_64' = @{
            signature = (Get-Content "$built.sig" -Raw).Trim()
            url       = "https://github.com/NessunaFiore/MeisPlayer/releases/download/$Tag/$name"
        }
    }
}
# Sin marca BOM: el lector de JSON la rechaza.
[IO.File]::WriteAllText((Join-Path $out 'latest.json'), ($manifest | ConvertTo-Json -Depth 5))

& (Join-Path $PSScriptRoot 'measure-size.ps1')
Write-Host "Sube estos dos archivos a la publicación $Tag`: $out"
