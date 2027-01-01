import { describe, expect, it } from 'vitest';
import type { Track } from '../../types/generated/Track';
import { albumDiscs, discOf, neighbour, type Disc } from './discs';

const song = (title: string, album: string | null): Track => ({
  id: `local:${title}`, ref: { kind: 'local', path: title }, title, artists: ['Ana'], album, durationMs: 1000, coverUrl: null, coverKey: null,
});
const one = song('Uno', 'Mar');
const two = song('Dos', 'Mar');
const three = song('Tres', 'Sol');
const loose = song('Suelta', null);
const albums = albumDiscs([one, two, three, loose]);
const list: Disc = { key: 'list:1', title: 'Viaje', artist: '', cover: null, mixed: true, tracks: [one, three] };

describe('discos del CD', () => {
  it('cada álbum es un disco y una canción suelta tiene el suyo', () => {
    expect(albums.map((d) => d.title)).toEqual(['Mar', 'Sol']);
    expect(discOf(two, albums, undefined).title).toBe('Mar');
    expect(discOf(loose, albums, undefined)).toMatchObject({ title: 'Suelta', tracks: [loose] });
  });
  it('la lista elegida sigue puesta solo mientras suene algo suyo', () => {
    expect(discOf(one, albums, list).key).toBe('list:1');
    expect(discOf(two, albums, list).title).toBe('Mar');
  });
  it('pasa de disco dando la vuelta', () => {
    expect(neighbour(albums, albums[1]?.key, 1)).toBe(albums[0]);
    expect(neighbour(albums, albums[0]?.key, -1)).toBe(albums[1]);
    expect(neighbour(albums, 'song:x', 1)).toBe(albums[0]);
    expect(neighbour([], undefined, 1)).toBeUndefined();
  });
});
