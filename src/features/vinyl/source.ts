import type { Track } from '../../types/generated/Track';

export type Source = { key: string; cover: string | null };
export type CoverList = { id: number; cover: string; trackIds: string[] };

const albumKey = (track: Track) => `${track.album ?? ''}|${track.artists[0] ?? ''}`.toLowerCase();

/** Una lista con imagen propia o un álbum entero se muestran con una sola carátula. */
export function singleSource(queued: Track[], lists: CoverList[]): Source | null {
  const [first] = queued;
  if (!first || queued.length < 2) return null;
  const ids = new Set(queued.map((t) => t.id));
  const list = lists.find((l) => l.trackIds.length === ids.size && l.trackIds.every((id) => ids.has(id)));
  if (list) return { key: `list:${list.id}`, cover: list.cover };
  const album = albumKey(first);
  if (!first.album || queued.some((t) => albumKey(t) !== album)) return null;
  return { key: `album:${album}`, cover: first.coverUrl ?? null };
}
