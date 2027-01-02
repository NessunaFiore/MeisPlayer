import { expect, it } from 'vitest';
import { coverSource, keepCoversLocal } from './covers';

it('solo los temas sin internet usan la copia guardada', () => {
  const url = 'https://i.ytimg.com/a.jpg?x=1&y=2';
  expect(coverSource(url)).toBe(url);
  keepCoversLocal();
  expect(new URL(coverSource(url)).searchParams.get('u')).toBe(url);
  expect(coverSource('http://cover.localhost/abc')).toBe('http://cover.localhost/abc');
});
