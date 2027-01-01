import type { DownloadRecord } from '../../types/generated/DownloadRecord';
import type { Track } from '../../types/generated/Track';

function normalizePath(path: string): string {
  return path.replace(/\//g, '\\').toLowerCase();
}

/** Índice en `songs` de la descarga local más reciente disponible, o 0 si no coincide ninguna. */
export function latestLocalIndex(songs: Track[], history: DownloadRecord[]): number {
  if (songs.length === 0) return 0;
  const byPath = new Map<string, number>();
  songs.forEach((song, index) => {
    if (song.ref.kind === 'local') byPath.set(normalizePath(song.ref.path), index);
  });
  for (const record of history) {
    if (record.failed || record.missing || !record.path) continue;
    const found = byPath.get(normalizePath(record.path));
    if (found !== undefined) return found;
  }
  return 0;
}
