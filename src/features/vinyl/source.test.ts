import { describe, expect, it } from 'vitest';
import type { Track } from '../../types/generated/Track';
import { singleSource } from './source';

const track = (id: string, album: string) => ({ id, album, artists: ['Ana'], coverUrl: album }) as Track;
const disco = [track('a', 'Uno'), track('b', 'Uno')];
const mix = [track('a', 'Uno'), track('c', 'Dos')];

describe('carátula única', () => {
  it('usa la portada del álbum si toda la cola es suya', () => {
    expect(singleSource(disco, [])).toEqual({ key: 'album:uno|ana', cover: 'Uno' });
  });
  it('usa la imagen de la lista, aunque mezcle álbumes y vaya desordenada', () => {
    const list = { id: 3, cover: 'mia', trackIds: ['c', 'a'] };
    expect(singleSource(mix, [list])).toEqual({ key: 'list:3', cover: 'mia' });
  });
  it('mantiene varias carátulas sin imagen propia o con una sola canción', () => {
    expect(singleSource(mix, [])).toBeNull();
    expect(singleSource(disco.slice(0, 1), [])).toBeNull();
  });
});
