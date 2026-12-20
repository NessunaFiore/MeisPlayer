import { describe, expect, it } from 'vitest';
import { dominantColor } from './dominant';

const pixels = (...colors: number[][]) => new Uint8ClampedArray(colors.flat());

describe('color de la portada', () => {
  it('elige el grupo más numeroso y lo promedia', () => {
    expect(dominantColor(pixels([200, 0, 0, 255], [204, 4, 0, 255], [0, 0, 255, 255]))).toBe(`#${'ca0200'}`);
  });
  it('ignora lo transparente', () => {
    expect(dominantColor(pixels([255, 255, 255, 0]))).toBeNull();
  });
});
