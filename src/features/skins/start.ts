import { player, queue } from '../../services/ipc/player';
import type { DownloadRecord } from '../../types/generated/DownloadRecord';
import type { Track } from '../../types/generated/Track';
import { latestLocalIndex } from './latestLocal';

/** Sigue con la canción descargada que sonaba, en su punto y con su cola. Si no hay, empieza en la última descarga. */
export async function startLocal(list: Track[], history: DownloadRecord[]): Promise<void> {
  const [{ item }, { items }] = await Promise.all([player.state(), queue.snapshot()]);
  const at = item ? list.findIndex((song) => song.id === item.track.id) : -1;
  if (at < 0) {
    await (list.length > 0 ? queue.load(list, latestLocalIndex(list, history)) : queue.clear());
    return;
  }
  const online = items.filter((one) => one.track.ref.kind !== 'local');
  for (const { itemId } of online) await queue.remove(itemId);
  // Con una sola canción no habría siguiente: detrás va el resto de la biblioteca.
  if (items.length - online.length <= 1 && list.length > 1) await queue.add([...list.slice(at + 1), ...list.slice(0, at)]);
}
