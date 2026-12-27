import { mini } from '../../services/ipc/mini';
import { downloads, type Batch, type DownloadOptions } from '../../services/ipc/downloads';
import type { AppError } from '../../services/ipc/invoke';
import { queryClient } from '../../services/queries/client';
import { useDownloadOptions } from '../../stores/downloadOptions';
import { useToasts } from '../../stores/toast';
import { useUi } from '../../stores/ui';
import type { Track } from '../../types/generated/Track';
import { errorKey } from '../player/errorKey';

const CHANNEL = 'meis-downloads';

/** El mini reproductor es otra ventana: pide a la principal que abra Descargas. */
export function onDownloadsRequested(open: () => void) {
  const channel = new BroadcastChannel(CHANNEL);
  channel.onmessage = open;
  return () => channel.close();
}

function showDownloads() {
  if (document.documentElement.dataset.frameless === undefined) return useUi.getState().navigate('downloads');
  const channel = new BroadcastChannel(CHANNEL);
  channel.postMessage(null);
  channel.close();
  void mini.close();
}

/** Con carpeta elegida, baja ya; la primera vez, abre Descargas para elegirla. */
async function begin(add: (options: DownloadOptions | null) => Promise<Batch>, count: number) {
  const { push } = useToasts.getState();
  try {
    const saved = (await downloads.state()).options;
    const options = { ...saved, ...useDownloadOptions.getState().changed };
    const ready = options.folder.trim() !== '';
    queryClient.setQueryData(['downloads', 'batch'], await add(ready ? options : null));
    if (ready) return push('info', 'toast.downloading', { count: String(count) });
    showDownloads();
    push('info', 'toast.chooseFolder');
  } catch (error) {
    push('error', errorKey((error as Partial<AppError>).code ?? 'generic'));
  }
}

export function downloadTracks(tracks: Track[]) {
  const online = tracks.filter((track) => track.ref.kind === 'stream');
  if (!online.length) return useToasts.getState().push('info', 'toast.nothingToDownload');
  void begin((options) => downloads.addTracks(online, options), online.length);
}

export function downloadAgain(ids: number[]) {
  const each = async (options: DownloadOptions | null) => {
    let batch = await downloads.state();
    for (const id of ids) batch = await downloads.retry(id, options);
    return batch;
  };
  return begin(each, ids.length);
}
