import { describe, expect, it } from 'vitest';
import { keyValue, valueAt } from './math';

const range = { min: 0, max: 100, step: 5 };

describe('slider', () => {
  it('convierte la posición del puntero y la limita', () => {
    expect(valueAt(150, 100, 200, range)).toBe(25);
    expect(valueAt(-10, 100, 200, range)).toBe(0);
    expect(valueAt(900, 100, 200, range)).toBe(100);
    expect(valueAt(10, 0, 0, range)).toBe(0);
  });

  it('responde al teclado', () => {
    expect(keyValue('ArrowRight', 50, range)).toBe(55);
    expect(keyValue('PageDown', 50, range)).toBe(40);
    expect(keyValue('End', 50, range)).toBe(100);
    expect(keyValue('a', 50, range)).toBeNull();
  });
});
