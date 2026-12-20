import { describe, expect, it } from 'vitest';
import type { Track } from '../../types/generated/Track';
import { albumsOf, artistsOf, filterTracks } from './groups';

const track = (title: string, artist: string, album: string | null, coverKey: string | null): Track => ({
  id: title,
  ref: { kind: 'local', path: title },
  title,
  artists: artist ? [artist] : [],
  album,
  durationMs: null,
  coverUrl: null,
  coverKey,
});

const songs = [
  track('Canción', 'Ana', 'Éxitos', 'a'),
  track('Otra', 'Beto', 'Éxitos', 'b'),
  track('Suelta', '', null, null),
];

describe('biblioteca', () => {
  it('separa álbumes homónimos y omite lo que no tiene álbum o artista', () => {
    expect(albumsOf(songs).map((g) => g.key)).toEqual(['a', 'b']);
    expect(artistsOf(songs).map((g) => g.title)).toEqual(['Ana', 'Beto']);
  });

  it('busca sin acentos en título, artista y álbum', () => {
    expect(filterTracks(songs, 'cancion').map((t) => t.title)).toEqual(['Canción']);
    expect(filterTracks(songs, 'exitos')).toHaveLength(2);
    expect(filterTracks(songs, ' ')).toHaveLength(3);
  });
});
