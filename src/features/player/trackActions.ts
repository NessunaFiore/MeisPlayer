import { Download, ListStart, Play, Radio, Share2 } from 'lucide-react';
import { downloadTracks } from '../downloads/startDownload';
import { libraryActions } from '../library/trackMenu';
import type { MessageKey } from '../../i18n/keys';
import { downloads } from '../../services/ipc/downloads';
import { explore } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import type { MenuEntry } from '../../stores/menu';
import { isOnlyThere } from '../../stores/phonePlayer';
import { useToasts } from '../../stores/toast';
import type { Track } from '../../types/generated/Track';

type T = (key: MessageKey) => string;

/** Acciones comunes a cualquier pista; las de streaming añaden radio, descarga y enlace. */
export function trackActions(track: Track, t: T): MenuEntry[] {
  if (isOnlyThere(track)) return [];
  const entries: MenuEntry[] = [
    { label: t('menu.playNow'), icon: Play, run: () => void queue.playNow(track) },
    { label: t('menu.addToQueue'), icon: ListStart, run: () => void queue.add([track]) },
  ];
  if (track.ref.kind === 'stream') {
    const { videoId } = track.ref;
    entries.push({
      label: t('menu.startRadio'),
      icon: Radio,
      run: () =>
        void explore.startRadio(track).catch(() => useToasts.getState().push('error', 'error.network')),
    });
    const link = `https://www.youtube.com/watch?v=${videoId}`;
    entries.push({
      label: t('menu.download'),
      icon: Download,
      run: () => downloadTracks([track]),
      unless: () => downloads.has(videoId),
    });
    entries.push({
      label: t('menu.share'),
      icon: Share2,
      run: () =>
        void navigator.clipboard
          .writeText(link)
          .then(() => useToasts.getState().push('info', 'toast.linkCopied')),
    });
  }
  return [...entries, ...libraryActions(track, t)];
}
