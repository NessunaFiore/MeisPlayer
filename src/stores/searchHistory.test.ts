import { describe, expect, it } from 'vitest';
import { pushTerm } from './searchHistory';

describe('pushTerm', () => {
  it('trims, deduplicates case-insensitively and moves to front', () => {
    const start = ['Radiohead', 'Enjambre'];
    expect(pushTerm(start, '  enjambre  ')).toEqual(['enjambre', 'Radiohead']);
  });

  it('ignores empty or 1-char terms', () => {
    expect(pushTerm(['Radiohead'], ' ')).toEqual(['Radiohead']);
    expect(pushTerm(['Radiohead'], 'a')).toEqual(['Radiohead']);
  });

  it('caps history to 12 items', () => {
    let list: string[] = [];
    for (let i = 1; i <= 15; i += 1) list = pushTerm(list, `term-${i}`);
    expect(list).toHaveLength(12);
    expect(list[0]).toBe('term-15');
    expect(list[11]).toBe('term-4');
  });
});
