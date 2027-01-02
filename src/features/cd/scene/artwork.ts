import { dominantColor } from '../../../hooks/dominant';
import { coverSource } from '../../../services/covers';
import { PAPER, PEN, PRINT, discTone, readable, type DiscTone } from '../../../styles/disc';
import type { Scene, Skin } from './Scene';

/** Lo que se imprime en la caja y en el disco. `mixed`: grabado en casa, con el nombre a mano. */
export type Look = { key: string; title: string; artist: string; cover: string | null; mixed: boolean };
export type Artwork = { skin: Skin; tone: DiscTone };

const HAND = '"Segoe Print", "Comic Sans MS", cursive';
const TYPE = '"Segoe UI", Arial, sans-serif';

function load(url: string): Promise<HTMLImageElement | null> {
  return new Promise((done) => {
    const image = new Image();
    image.crossOrigin = 'anonymous';
    image.onload = () => done(image);
    image.onerror = () => done(null);
    image.src = url;
  });
}

function sheet(side: number, paint: (g: CanvasRenderingContext2D, side: number) => void): HTMLCanvasElement {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = side;
  const g = canvas.getContext('2d', { willReadFrequently: side < 100 });
  if (g) paint(g, side);
  return canvas;
}

/** La imagen llena el cuadrado sin deformarse. */
function fill(g: CanvasRenderingContext2D, image: HTMLImageElement, side: number, margin = 0) {
  const size = Math.min(image.naturalWidth, image.naturalHeight);
  g.drawImage(image, (image.naturalWidth - size) / 2, (image.naturalHeight - size) / 2, size, size, -margin, -margin, side + margin * 2, side + margin * 2);
}

function write(g: CanvasRenderingContext2D, text: string, x: number, y: number, width: number) {
  let shown = text;
  while (shown.length > 4 && g.measureText(shown).width > width) shown = shown.slice(0, -2);
  g.fillText(shown === text ? text : `${shown.trimEnd()}…`, x, y);
}

function flat(color: string) {
  return (g: CanvasRenderingContext2D, side: number) => {
    g.fillStyle = color;
    g.fillRect(0, 0, side, side);
  };
}

/** La portada difuminada sobre su color, tan marcada como se pueda sin que las letras dejen de leerse. */
function blurred(g: CanvasRenderingContext2D, image: HTMLImageElement, side: number, tone: DiscTone) {
  for (const strength of [0.5, 0.4, 0.3, 0.2, 0.1]) {
    flat(tone.bg)(g, side);
    g.globalAlpha = strength;
    g.filter = 'blur(5px)';
    fill(g, image, side, 12);
    g.filter = 'none';
    g.globalAlpha = 1;
    if (readable(g.getImageData(0, 0, side, side).data, tone.ink)) return;
  }
  flat(tone.bg)(g, side);
}

function handwritten(look: Look) {
  return sheet(512, (g, side) => {
    flat(PAPER)(g, side);
    g.translate(side / 2, side / 2);
    g.rotate(-0.07);
    g.fillStyle = PEN;
    g.font = `700 62px ${HAND}`;
    g.textAlign = 'center';
    write(g, look.title, 0, 20, 440);
  });
}

function burned(look: Look) {
  return sheet(512, (g, side) => {
    const metal = g.createLinearGradient(0, 0, side, side);
    metal.addColorStop(0, PRINT.metalLight);
    metal.addColorStop(1, PRINT.metalDark);
    g.fillStyle = metal;
    g.fillRect(0, 0, side, side);
    g.textAlign = 'center';
    g.fillStyle = PEN;
    g.font = `700 46px ${HAND}`;
    write(g, look.title, side / 2, 118, 330);
  });
}

function printed(look: Look, image: HTMLImageElement) {
  return sheet(512, (g, side) => {
    fill(g, image, side);
    g.textAlign = 'center';
    g.shadowColor = PRINT.shadow;
    g.shadowBlur = 8;
    g.fillStyle = PRINT.text;
    g.font = `600 24px ${TYPE}`;
    write(g, look.title, side / 2, 396, 300);
    g.font = `400 20px ${TYPE}`;
    write(g, look.artist, side / 2, 424, 260);
  });
}

function majority(image: HTMLImageElement): string | null {
  const g = sheet(48, (context, side) => fill(context, image, side)).getContext('2d');
  return g ? dominantColor(g.getImageData(0, 0, 48, 48).data) : null;
}

/** Prepara la portada, su interior difuminado, el disco impreso y el color de la contraportada. */
export async function artwork(scene: Scene, look: Look): Promise<Artwork> {
  const image = look.mixed || !look.cover ? null : await load(coverSource(look.cover));
  const tone = discTone(image && majority(image));
  const inside = sheet(256, (g, side) => {
    flat(PRINT.blank)(g, side);
    if (!image) return;
    g.filter = 'blur(13px) brightness(.82)';
    fill(g, image, side, 20);
  });
  const sheets = {
    cover: image ? sheet(512, (g, side) => fill(g, image, side)) : handwritten(look),
    disc: image ? printed(look, image) : burned(look),
    inside,
    back: image ? sheet(256, (g, side) => blurred(g, image, side, tone)) : sheet(64, flat(tone.bg)),
  };
  return {
    tone,
    skin: { cover: scene.texture(sheets.cover), disc: scene.texture(sheets.disc), inside: scene.texture(sheets.inside), back: scene.texture(sheets.back) },
  };
}
