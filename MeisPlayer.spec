# -*- mode: python ; coding: utf-8 -*-
import os

from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = [
    ('recursos/imagenes/Mei.ico', 'recursos/imagenes'),
    ('recursos/imagenes/Mei.png', 'recursos/imagenes'),
    ('recursos/imagenes/tutorial_1.jpg', 'recursos/imagenes'),
    ('recursos/imagenes/tutorial_2.jpg', 'recursos/imagenes'),
    ('recursos/imagenes/tutorial_3.jpg', 'recursos/imagenes'),
    ('recursos/kofi/kofi_logo.png', 'recursos/kofi'),
    ('recursos/kofi/kofi_symbol.png', 'recursos/kofi'),
    ('recursos/imagenes/Temas/tema2.png', 'recursos/imagenes/Temas'),
    ('recursos/imagenes/Temas/tema1.png', 'recursos/imagenes/Temas'),
    ('recursos/imagenes/Temas/Tema vinyl/Fondo vinil.png', 'recursos/imagenes/Temas/Tema vinyl'),
    ('recursos/imagenes/Temas/Tema vinyl/vinyl.png', 'recursos/imagenes/Temas/Tema vinyl'),
    ('recursos/imagenes/Temas/Tema vinyl/portada album.png', 'recursos/imagenes/Temas/Tema vinyl'),
    ('recursos/fuentes/Milesdane.ttf', 'recursos/fuentes'),
    ('recursos/fuentes/Minecraft.ttf', 'recursos/fuentes'),
    ('ffmpeg.exe', '.'),
    ('ffprobe.exe', '.'),
]
egg_resources = (
    ('recursos/Egg/Egg.png', 'recursos/Egg'),
    ('recursos/Egg/foxy.gif', 'recursos/Egg'),
    ('recursos/Egg/Foxy.mp3', 'recursos/Egg'),
)
datas.extend(
    (source, destination)
    for source, destination in egg_resources
    if os.path.isfile(source)
)

if os.path.isdir('recursos/NO TOCAR'):
    datas.append(('recursos/NO TOCAR', 'recursos/NO TOCAR'))
if os.path.isdir('recursos/Discord'):
    datas.append(('recursos/Discord', 'recursos/Discord'))
if os.path.isfile('recursos/windows-platform-logo.png'):
    datas.append(('recursos/windows-platform-logo.png', 'recursos'))
if os.path.isdir('recursos/YouTube_Icon'):
    datas.append(('recursos/YouTube_Icon', 'recursos/YouTube_Icon'))

binaries = []
hiddenimports = []

# --- NUEVO: incluir los módulos de idioma ---
# Recopila todos los submódulos de Conf_idioma para que PyInstaller
# empaquete idioma_manager, seleccion_idioma y los diccionarios esp/eng/prt/itl.
hiddenimports += collect_submodules('Conf_idioma')
hiddenimports += collect_submodules('meisplayer')
# También los añadimos como datos por si acaso (por si el usuario edita los .py
# después de compilar y quiere mantener la carpeta visible).
datas.append(('Conf_idioma', 'Conf_idioma'))
# ------------------------------------------

tmp_ret = collect_all('ytmusicapi')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('winotify')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['Main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MeisPlayer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['recursos/imagenes/Mei.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='MeisPlayer',
)