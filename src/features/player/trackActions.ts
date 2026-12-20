import { Copy, ListEnd, ListStart, Play, Radio } from 'lucide-react';
import { libraryActions } from '../library/trackMenu';
import type { MessageKey } from '../../i18n/keys';
import { explore } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import type { MenuEntry } from '../../stores/menu';
import { useToasts } from '../../stores/toast';
import type { Track } from '../../types/generated/Track';

type T = (key: MessageKey) => string;

/** Acciones comunes a cualquier pista. Descargas añade las suyas en su fase. */
export function trackActions(track: Track, t: T): MenuEntry[] {
  const entries: MenuEntry[] = [
    { label: t('menu.playNow'), icon: Play, run: () => void queue.playNow(track) },
    { label: t('menu.playNext'), icon: ListStart, run: () => void queue.playNext([track]) },
    { label: t('menu.addToQueue'), icon: ListEnd, run: () => void queue.add([track]) },
  ];
  if (track.ref.kind === 'stream') {
    entries.push({
      label: t('menu.startRadio'),
      icon: Radio,
      run: () =>
        void explore.startRadio(track).catch(() => useToasts.getState().push('error', 'error.network')),
    });
    const link = `https://music.youtube.com/watch?v=${track.ref.videoId}`;
    entries.push({
      label: t('menu.copyLink'),
      icon: Copy,
      run: () =>
        void navigator.clipboard
          .writeText(link)
          .then(() => useToasts.getState().push('info', 'toast.linkCopied')),
    });
  }
  return [...entries, ...libraryActions(track, t)];
}
