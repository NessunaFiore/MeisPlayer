# Mide el instalador y los componentes que quedan instalados (tras "npm run tauri build").
$ErrorActionPreference = 'Stop'
$release = 'C:\dev\meisplayer-target\release'
function Get-Size($paths) {
    $sum = (Get-Item $paths -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
    [math]::Round($sum / 1MB, 1)
}
$setup = Get-ChildItem "$release\bundle\nsis\*.exe" | Sort-Object LastWriteTime | Select-Object -Last 1
$parts = [ordered]@{
    'Aplicacion (meisplayer.exe)' = Get-Size "$release\meisplayer.exe"
    'ffmpeg + ffprobe'            = Get-Size "$release\ffmpeg.exe", "$release\ffprobe.exe"
    'DLL de FFmpeg'               = Get-Size "$release\*.dll"
    'yt-dlp'                      = Get-Size "$release\yt-dlp.exe"
    'Deno'                        = Get-Size "$release\deno.exe"
    'Licencias'                   = Get-Size "$release\licenses\*"
}
$parts.GetEnumerator() | ForEach-Object { '{0,-30} {1,8} MiB' -f $_.Key, $_.Value }
'{0,-30} {1,8} MiB' -f 'Instalado (suma)', ([math]::Round(($parts.Values | Measure-Object -Sum).Sum, 1))
'{0,-30} {1,8} MiB  ({2} bytes)' -f 'Instalador', (Get-Size $setup.FullName), $setup.Length
