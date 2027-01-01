import type { Track } from '../../types/generated/Track';
import { albumKey, albumsOf } from '../library/groups';
import type { Look } from './scene/artwork';

/** Un CD: un álbum de la biblioteca, una lista grabada en casa o una canción suelta. */
export type Disc = Look & { tracks: Track[] };

export const albumDiscs = (songs: Track[]): Disc[] =>
  albumsOf(songs).map(({ key, title, subtitle, coverUrl, tracks }) => ({ key: `album:${key}`, title, artist: subtitle, cover: coverUrl, mixed: false, tracks }));

const single = (track: Track): Disc => ({ key: `song:${track.id}`, title: track.title, artist: track.artists.join(', '), cover: track.coverUrl, mixed: false, tracks: [track] });

/** El disco puesto: la lista elegida mientras suene algo suyo y, si no, el álbum de la canción. */
export function discOf(current: Track, albums: Disc[], list: Disc | undefined): Disc {
  if (list?.tracks.some((t) => t.id === current.id)) return list;
  const key = `album:${albumKey(current)}`;
  return (current.album && albums.find((d) => d.key === key)) || single(current);
}

/** El de al lado en la estantería, dando la vuelta al llegar al final. */
export function neighbour(shelf: Disc[], key: string | undefined, by: 1 | -1): Disc | undefined {
  const at = shelf.findIndex((d) => d.key === key);
  if (at < 0) return shelf.at(by > 0 ? 0 : -1);
  return shelf[(at + by + shelf.length) % shelf.length];
}
