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
    expect(albumsOf(songs).map((g) => g.subtitle)).toEqual(['Ana', 'Beto']);
    expect(artistsOf(songs).map((g) => g.title)).toEqual(['Ana', 'Beto']);
  });

  it('une en un solo álbum pistas con distintos colaboradores del mismo artista principal', () => {
    const album = [
      track('Pista 1', 'Ramona, David Velasco', 'Los Himnos del Amor', 'c1'),
      track('Pista 2', 'Ramona', 'Los Himnos del Amor', 'c2'),
      track('Pista 3', 'Ramona, É Arenas', 'Los Himnos del Amor', 'c3'),
    ];
    const groups = albumsOf(album);
    expect(groups).toHaveLength(1);
    expect(groups[0]?.subtitle).toBe('Ramona');
    expect(groups[0]?.tracks).toHaveLength(3);
    const artists = artistsOf(album);
    expect(artists).toHaveLength(1);
    expect(artists[0]?.title).toBe('Ramona');
    expect(artists[0]?.tracks).toHaveLength(3);
  });

  it('limpia sufijos temáticos de YouTube (- Tema, - Topic) en álbumes y artistas', () => {
    const album = [
      track('Cartas Marinas', 'Karen y Los Remedios', 'Silencio Remixes', 'a1'),
      track('Las Muchachas', 'Karen y Los Remedios - Tema', 'Silencio Remixes', 'a2'),
      track('Silencio', 'Karen y Los Remedios - Topic', 'Silencio Remixes', 'a3'),
    ];
    expect(albumsOf(album)).toHaveLength(1);
    expect(albumsOf(album)[0]?.subtitle).toBe('Karen y Los Remedios');
    expect(artistsOf(album)).toHaveLength(1);
    expect(artistsOf(album)[0]?.title).toBe('Karen y Los Remedios');
  });

  it('busca sin acentos en título, artista y álbum', () => {
    expect(filterTracks(songs, 'cancion').map((t) => t.title)).toEqual(['Canción']);
    expect(filterTracks(songs, 'exitos')).toHaveLength(2);
    expect(filterTracks(songs, ' ')).toHaveLength(3);
  });
});
