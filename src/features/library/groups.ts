import type { Track } from '../../types/generated/Track';

export type Group = { key: string; title: string; subtitle: string; coverUrl: string | null; tracks: Track[] };

const COLLAB_SPLIT = /\s*(?:,|;|\bfeat\.?|\bft\.?|\bfeaturing\b)\s*/i;
const TOPIC_SUFFIX = /\s*-\s*(?:topic|tema|argomento|thema|thème|theme|トピック|주제|тема|主题|主題)\s*$/iu;
const collator = new Intl.Collator(undefined, { sensitivity: 'base', numeric: true });

const fold = (text: string) => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

/** Quita el sufijo de canal temático de YouTube (`- Tema`, `- Topic`, etc.). */
export const cleanArtist = (raw: string) => raw.trim().replace(TOPIC_SUFFIX, '').trim();

/** Primer artista acreditado, ignorando colaboradores tras coma o feat. */
export function primaryArtist(track: Track): string {
  const first = cleanArtist(track.artists[0] ?? '');
  return first.split(COLLAB_SPLIT)[0]?.trim() || first;
}

/** Agrupa el mismo álbum aunque algunas pistas incluyan colaboradores en `artist`. */
export const albumKey = (track: Track) => {
  if (!track.album) return '';
  const owner = primaryArtist(track);
  return owner ? `${fold(track.album.trim())}|${fold(owner)}` : (track.coverKey ?? fold(track.album.trim()));
};

function group(tracks: Track[], keyOf: (t: Track) => string | undefined, titleOf: (t: Track) => string): Group[] {
  const found = new Map<string, Group>();
  for (const track of tracks) {
    const key = keyOf(track);
    if (!key) continue;
    const credit = track.artists.map(cleanArtist).filter(Boolean).join(', ');
    let entry = found.get(key);
    if (!entry) {
      entry = { key, title: titleOf(track), subtitle: credit, coverUrl: track.coverUrl, tracks: [] };
      found.set(key, entry);
    } else if (credit && (!entry.subtitle || credit.length < entry.subtitle.length)) {
      entry.subtitle = credit;
    }
    entry.coverUrl ??= track.coverUrl;
    entry.tracks.push(track);
  }
  return [...found.values()].sort((a, b) => collator.compare(a.title, b.title));
}

export const artistKey = (track: Track) => {
  const name = primaryArtist(track);
  return name ? fold(name) : '';
};

export const albumsOf = (tracks: Track[]) =>
  group(tracks, (t) => (t.album ? albumKey(t) : undefined), (t) => t.album ?? '');

export const artistsOf = (tracks: Track[]) =>
  group(tracks, (t) => artistKey(t) || undefined, (t) => primaryArtist(t));

/** Busca en título, artista y álbum sin distinguir mayúsculas ni acentos. */
export function filterTracks(tracks: Track[], query: string): Track[] {
  const wanted = fold(query.trim());
  if (!wanted) return tracks;
  return tracks.filter((t) => fold(`${t.title} ${t.artists.join(' ')} ${t.album ?? ''}`).includes(wanted));
}
