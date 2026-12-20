import type { Track } from '../../types/generated/Track';

export type Group = { key: string; title: string; subtitle: string; coverUrl: string | null; tracks: Track[] };

/** La clave de portada ya distingue álbumes homónimos de artistas distintos. */
export const albumKey = (track: Track) => track.coverKey ?? track.album ?? '';

function group(tracks: Track[], keyOf: (t: Track) => string | undefined, titleOf: (t: Track) => string): Group[] {
  const found = new Map<string, Group>();
  for (const track of tracks) {
    const key = keyOf(track);
    if (!key) continue;
    let entry = found.get(key);
    if (!entry) {
      entry = { key, title: titleOf(track), subtitle: track.artists.join(', '), coverUrl: track.coverUrl, tracks: [] };
      found.set(key, entry);
    }
    entry.coverUrl ??= track.coverUrl;
    entry.tracks.push(track);
  }
  return [...found.values()].sort((a, b) => a.title.localeCompare(b.title));
}

export const albumsOf = (tracks: Track[]) =>
  group(tracks, (t) => (t.album ? albumKey(t) : undefined), (t) => t.album ?? '');

export const artistsOf = (tracks: Track[]) => group(tracks, (t) => t.artists[0], (t) => t.artists[0] ?? '');

/** Busca en título, artista y álbum sin distinguir mayúsculas ni acentos. */
export function filterTracks(tracks: Track[], query: string): Track[] {
  const fold = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
  const wanted = fold(query.trim());
  if (!wanted) return tracks;
  return tracks.filter((t) => fold(`${t.title} ${t.artists.join(' ')} ${t.album ?? ''}`).includes(wanted));
}
