import { describe, expect, it } from 'vitest';
import { buildCustomPalette, contrast, mix, textOn } from './palette';

describe('paleta personalizada', () => {
  it('mezcla y elige texto legible', () => {
    expect(mix('#000000', '#ffffff', 0.5)).toBe('#808080');
    expect(textOn('#ffffff')).toBe('#16161a');
    expect(textOn('#000000')).toBe('#ffffff');
  });

  it('mantiene contraste AA en fondos claros y oscuros', () => {
    for (const background of ['#16111B', '#F4F5F7']) {
      const palette = buildCustomPalette('#F044A8', background);
      expect(contrast(palette['--color-text'] ?? '', background)).toBeGreaterThan(4.5);
    }
  });
});
