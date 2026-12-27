import { Download, ListPlus, ListStart, Play } from 'lucide-react';
import type { MouseEvent } from 'react';
import type { MessageKey } from '../../i18n/keys';
import type { AppError } from '../../services/ipc/invoke';
import { playlists } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import { queryClient } from '../../services/queries/client';
import { useMenu, type MenuEntry } from '../../stores/menu';
import { useToasts } from '../../stores/toast';
import type { Collection } from '../../types/generated/Collection';
import type { ListRef } from '../../types/generated/ListRef';
import type { PlaylistSummary } from '../../types/generated/PlaylistSummary';
import type { Track } from '../../types/generated/Track';
import { downloadTracks } from '../downloads/startDownload';
import { collectionQuery } from '../explore/collectionQuery';
import { tracksOf } from '../explore/tracksOf';
import { errorKey } from '../player/errorKey';

type T = (key: MessageKey) => string;

/** Toda la lista suena a continuación, en su orden. */
export const enqueue = (tracks: Track[]) =>
  attempt(async () => {
    if (!tracks.length) return;
    await queue.add(tracks);
    useToasts.getState().push('info', 'toast.queued', { count: String(tracks.length) });
  });

async function attempt(action: () => Promise<void>) {
  try {
    await action();
  } catch (error) {
    useToasts.getState().push('error', errorKey((error as Partial<AppError>).code ?? 'generic'));
  }
}

const show = (event: MouseEvent, entries: MenuEntry[]) => {
  event.preventDefault();
  useMenu.getState().open(event.clientX, event.clientY, entries);
};

const playAll = async (tracks: Track[]) => {
  if (tracks.length) await queue.replace(tracks, 0);
};

/** Las canciones de una colección; las demás secciones son sugerencias. */
async function songsOf(collection: Collection) {
  const { sections } = await queryClient.fetchQuery(collectionQuery(collection));
  return sections.slice(0, 1).flatMap(tracksOf);
}

export const playSaved = (list: PlaylistSummary) => void attempt(async () => playAll(await playlists.tracks(list.id)));

/** Suena sin abrirla. */
export const playCollection = (collection: Collection) =>
  void attempt(async () => {
    useToasts.getState().push('info', 'toast.opening');
    await playAll(await songsOf(collection));
  });

/** Un álbum ya se agrupa solo en la biblioteca; una lista hay que crearla. */
export const listOf = ({ kind, id, title }: Collection): ListRef | null =>
  kind === 'playlist' || kind === 'mix' ? { id, name: title } : null;

/** Se guarda en la biblioteca sin descargarla. */
export const canSave = ({ kind }: Collection) => kind === 'playlist' || kind === 'album';

export const saveCollection = (collection: Collection) =>
  void attempt(async () => {
    await playlists.import(collection.id, collection.title);
    useToasts.getState().push('info', 'toast.imported');
    await queryClient.invalidateQueries({ queryKey: ['playlists'] });
  });

/** Clic derecho en una lista guardada. */
export const savedMenu = (event: MouseEvent, list: PlaylistSummary, t: T) =>
  show(event, [
    { label: t('menu.playNow'), icon: Play, run: () => playSaved(list) },
    { label: t('menu.addToQueue'), icon: ListStart, run: () => void attempt(async () => enqueue(await playlists.tracks(list.id))) },
    { label: t('menu.download'), icon: Download, run: () => void attempt(async () => downloadTracks(await playlists.tracks(list.id))) },
  ]);

/** Clic derecho en una lista, un álbum o una mezcla. `inLibrary`: ya sale en la biblioteca y no se ofrece importarla. */
export function collectionMenu(event: MouseEvent, collection: Collection, t: T, inLibrary = false) {
  if (!['playlist', 'album', 'mix'].includes(collection.kind)) return;
  const songs = async () => {
    useToasts.getState().push('info', 'toast.preparing');
    return songsOf(collection);
  };
  show(event, [
    { label: t('menu.playNow'), icon: Play, run: () => playCollection(collection) },
    { label: t('menu.addToQueue'), icon: ListStart, run: () => void attempt(async () => enqueue(await songs())) },
    { label: t('menu.download'), icon: Download, run: () => void attempt(async () => downloadTracks(await songs(), listOf(collection))) },
    ...(canSave(collection) && !inLibrary ? [{ label: t('playlists.import'), icon: ListPlus, run: () => saveCollection(collection) }] : []),
  ]);
}
