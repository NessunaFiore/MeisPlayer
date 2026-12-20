import type { Track } from '../../types/generated/Track';

export const SORTS = ['titleAsc', 'titleDesc', 'artist', 'album', 'longest', 'shortest'] as const;
export type Sort = (typeof SORTS)[number];

const text = new Intl.Collator(undefined, { sensitivity: 'base', numeric: true });
const title = (a: Track, b: Track) => text.compare(a.title, b.title);
const artist = (t: Track) => t.artists[0] ?? '';
const album = (t: Track) => t.album ?? '';
const duration = (t: Track) => t.durationMs ?? 0;

const COMPARE: Record<Sort, (a: Track, b: Track) => number> = {
  titleAsc: title,
  titleDesc: (a, b) => title(b, a),
  artist: (a, b) => text.compare(artist(a), artist(b)) || text.compare(album(a), album(b)) || title(a, b),
  album: (a, b) => text.compare(album(a), album(b)) || title(a, b),
  longest: (a, b) => duration(b) - duration(a),
  shortest: (a, b) => duration(a) - duration(b),
};

/** Copia ordenada; la lista original no cambia. */
export const sortTracks = (tracks: Track[], sort: Sort) => [...tracks].sort(COMPARE[sort]);
