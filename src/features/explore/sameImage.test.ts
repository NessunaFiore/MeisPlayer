import { expect, it } from 'vitest';
import { sameImage } from './sameImage';

it('reconoce la foto de perfil aunque cambien tamaño y recorte', () => {
  const banner = 'https://x/a=w1440-h600-p-l90-rj';
  expect(sameImage(banner, [null, 'http://cover.localhost/artist/1.jpg', 'https://x/a=w544-h544-l90-rj'])).toBe(true);
  expect(sameImage(banner, ['https://x/b=w544-h544-l90-rj', undefined])).toBe(false);
});
