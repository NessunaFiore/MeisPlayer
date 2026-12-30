import { Disc3, FolderOpen, Heart, Info, ListPlus, Trash2, User } from 'lucide-react';
import type { MessageKey } from '../../i18n/keys';
import { playlists } from '../../services/ipc/explore';
import { library } from '../../services/ipc/library';
import { queryClient } from '../../services/queries/client';
import { favoriteLabel, isFavorite } from '../../services/queries/favorites';
import { useMenu, type MenuEntry } from '../../stores/menu';
import { useToasts } from '../../stores/toast';
import { useUi } from '../../stores/ui';
import type { Track } from '../../types/generated/Track';
import { albumKey, artistKey } from './groups';
import { useProperties } from './properties';

type T = (key: MessageKey) => string;

/** Ejecuta, avisa si falla y vuelve a pedir lo que haya cambiado. */
async function apply(action: Promise<unknown>, key: string, done?: MessageKey) {
  try {
    await action;
    if (done) useToasts.getState().push('info', done);
    await queryClient.invalidateQueries({ queryKey: [key] });
  } catch {
    useToasts.getState().push('error', 'error.generic');
  }
}

async function chooseList(track: Track, t: T, x: number, y: number) {
  const lists = await queryClient.fetchQuery({ queryKey: ['playlists'], queryFn: playlists.list });
  const entries: MenuEntry[] = lists.map((list) => ({
    label: list.name,
    icon: ListPlus,
    run: () => void apply(playlists.add(list.id, [track]), 'playlists', 'toast.added'),
  }));
  useMenu.getState().open(x, y, entries.length ? entries : [{ label: t('playlists.none'), icon: ListPlus, run: () => undefined }]);
}

/** Lo que se puede hacer con una canción respecto a la biblioteca y las listas. */
export function libraryActions(track: Track, t: T): MenuEntry[] {
  const { showLibrary } = useUi.getState();
  const loved = isFavorite(track.id);
  const entries: MenuEntry[] = [
    {
      label: t(favoriteLabel(loved)),
      icon: Heart,
      filled: loved,
      run: () => void apply(playlists.toggleFavorite(track), 'playlists'),
    },
    {
      label: t('menu.addToPlaylist'),
      icon: ListPlus,
      run: () => {
        const menu = { x: innerWidth / 2, y: innerHeight / 3 };
        void chooseList(track, t, menu.x, menu.y);
      },
    },
  ];
  if (track.ref.kind !== 'local') return entries;
  const { path } = track.ref;
  if (track.album) {
    entries.push({ label: t('menu.viewAlbum'), icon: Disc3, run: () => showLibrary('albums', albumKey(track)) });
  }
  const artist = artistKey(track);
  if (artist) entries.push({ label: t('menu.viewArtist'), icon: User, run: () => showLibrary('artists', artist) });
  entries.push(
    { label: t('menu.showInFolder'), icon: FolderOpen, run: () => void apply(library.showInFolder(path), 'songs') },
    { label: t('menu.properties'), icon: Info, run: () => useProperties.getState().show(track) },
    { label: t('menu.removeFromLibrary'), icon: Trash2, run: () => void apply(library.removeTrack(path), 'songs') },
  );
  return entries;
}
