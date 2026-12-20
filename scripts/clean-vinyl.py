"""Lee los originales de v5 (sin tocarlos) y escribe versiones limpias en v6."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

OUT = str(Path(__file__).resolve().parent.parent / 'src' / 'assets' / 'vinyl') + '/'
S = 4  # sobremuestreo para bordes sin dientes

def smooth(size, paint):
    mask = Image.new('L', (size[0] * S, size[1] * S), 0)
    paint(ImageDraw.Draw(mask))
    return mask.resize(size, Image.LANCZOS)

# Disco: círculo exacto.
disc = Image.open('vinyl.png').convert('RGBA')
cx, cy, r = 461, 412, 394
box = (cx - r, cy - r, cx + r, cy + r)
disc = disc.crop(box)
mask = smooth(disc.size, lambda d: d.ellipse([2 * S, 2 * S, (2 * r - 2) * S, (2 * r - 2) * S], fill=255))
disc.putalpha(mask)
label = smooth(disc.size, lambda d: d.ellipse([(r - 131) * S, (r - 131) * S, (r + 131) * S, (r + 131) * S], fill=255))
disc.paste((242, 242, 242, 255), (0, 0), label)
disc.save(OUT + 'disc.webp', quality=92, method=6)

# Caja: se rehace el lado que tapaba el disco pintado y se perfila el borde.
base = Image.open('Fondo vinil.png').convert('RGBA')
clean = base.copy()
# Textura tomada de la franja limpia más cercana y unión difuminada.
strip = base.crop((956, 0, 996, 822))
fill = Image.new('RGBA', (676, 822))
for i, x in enumerate(range(0, fill.width, strip.width)):
    fill.paste(ImageOps.mirror(strip) if i % 2 else strip, (x, 0))
fade = Image.new('L', fill.size, 255)
for x in range(90):
    ImageDraw.Draw(fade).line([(fill.width - 1 - x, 0), (fill.width - 1 - x, 822)], fill=int(255 * x / 90))
clean.paste(fill, (224, 0), fade)
clean.paste(ImageOps.mirror(base.crop((1096, 0, 1154, 822))), (166, 0))
left, top, right, bottom = 172, 24, 1148, 808
# Contorno en trapecio, como la caja de la foto, con esquinas redondeadas.
big = Image.new('L', (clean.width * S, clean.height * S), 0)
ImageDraw.Draw(big).polygon([(x * S, y * S) for x, y in [(188, 25), (1131, 25), (1146, 807), (174, 807)]], fill=255)
big = big.filter(ImageFilter.GaussianBlur(14 * S)).point(lambda v: 255 if v > 127 else 0)
shape = big.resize(clean.size, Image.LANCZOS)
clean.putalpha(shape)
clean = clean.crop((left, top - 1, right, bottom + 1))
clean.save(OUT + 'deck.webp', quality=92, method=6)
print('disco', disc.size, 'caja', clean.size)
