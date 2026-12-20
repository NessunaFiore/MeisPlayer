import type { LyricsDoc } from '../../types/generated/LyricsDoc';

/** Con `[offset:]` positivo la línea se muestra antes. */
export function effectiveMs(atMs: number, offsetMs: number): number {
  return Math.max(0, atMs - offsetMs);
}

/** Última línea cuya marca ya pasó; -1 antes de empezar. */
export function activeLine(doc: LyricsDoc, positionMs: number): number {
  if (!doc.synced) return -1;
  let low = 0;
  let high = doc.lines.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if (effectiveMs(doc.lines[middle]?.atMs ?? 0, doc.offsetMs) <= positionMs) low = middle + 1;
    else high = middle;
  }
  return low - 1;
}

/** Las `count` líneas alrededor de la activa, para la ventana flotante. */
export function around(doc: LyricsDoc, active: number, count: number): { index: number; text: string }[] {
  const start = Math.max(0, Math.min(active - Math.floor(count / 2), doc.lines.length - count));
  return doc.lines.slice(start, start + count).map((line, i) => ({ index: start + i, text: line.text }));
}
