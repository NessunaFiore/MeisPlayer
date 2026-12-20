import { describe, expect, it } from 'vitest';
import type { LyricsDoc } from '../../types/generated/LyricsDoc';
import { activeLine, around } from './timing';

const doc: LyricsDoc = {
  lines: [1000, 2000, 2000, 5000, 6000, 7000].map((atMs, i) => ({ atMs, text: `l${i}` })),
  synced: true,
  source: 'sidecar',
  offsetMs: 0,
};

describe('sincronía de la letra', () => {
  it('elige la última línea alcanzada', () => {
    expect(activeLine(doc, 0)).toBe(-1);
    expect(activeLine(doc, 1999)).toBe(0);
    expect(activeLine(doc, 2000)).toBe(2);
    expect(activeLine(doc, 99999)).toBe(5);
  });

  it('adelanta con offset positivo y no sigue letras sin marcas', () => {
    expect(activeLine({ ...doc, offsetMs: 500 }, 500)).toBe(0);
    expect(activeLine({ ...doc, synced: false }, 9000)).toBe(-1);
  });

  it('recorta cinco líneas sin salirse', () => {
    expect(around(doc, -1, 5).map((l) => l.index)).toEqual([0, 1, 2, 3, 4]);
    expect(around(doc, 5, 5).map((l) => l.index)).toEqual([1, 2, 3, 4, 5]);
  });
});
