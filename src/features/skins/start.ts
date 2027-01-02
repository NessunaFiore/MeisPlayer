import { player, queue } from '../../services/ipc/player';
import type { DownloadRecord } from '../../types/generated/DownloadRecord';
import type { Track } from '../../types/generated/Track';
import { latestLocalIndex } from './latestLocal';

/** Se oye sin internet. */
export const playable = (track: Track, offline: Track[]) => track.ref.kind === 'local' || offline.some((song) => song.id === track.id);

/** De dónde sale la canción: la biblioteca o «Sin conexión». */
export const poolOf = (id: string | undefined, list: Track[], offline: Track[]) =>
  list.length === 0 || offline.some((song) => song.id === id) ? offline : list;

/** Sigue con la canción que sonaba, descargada o de «Sin conexión», en su punto y con su cola. Si no, empieza en la última descarga. */
export async function startLocal(list: Track[], history: DownloadRecord[], offline: Track[] = []): Promise<void> {
  const [{ item }, { items }] = await Promise.all([player.state(), queue.snapshot()]);
  const from = poolOf(item?.track.id, list, offline);
  const at = from.findIndex((song) => song.id === item?.track.id);
  if (at < 0) {
    await (from.length > 0 ? queue.load(from, latestLocalIndex(from, history)) : queue.clear());
    return;
  }
  const online = items.filter((one) => !playable(one.track, offline));
  for (const { itemId } of online) await queue.remove(itemId);
  // Con una sola canción no habría siguiente: detrás va el resto de la biblioteca o de la lista.
  if (items.length - online.length <= 1 && from.length > 1) await queue.add([...from.slice(at + 1), ...from.slice(0, at)]);
}
