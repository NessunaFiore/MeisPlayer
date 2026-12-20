import { describe, expect, it } from 'vitest';
import { readable } from './tint';

const hex = (rgb: string) => `#${rgb}`;

describe('color de la portada', () => {
  it('oscurece los claros y aclara el negro', () => {
    expect(readable(hex('ffffff'))).toBe(hex('5e5e5e'));
    expect(readable(hex('000000'))).toBe(hex('212121'));
    expect(readable(hex('ff0000'))).toBe(hex('5e2121'));
  });
});
