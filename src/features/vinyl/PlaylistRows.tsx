import { useQuery } from '@tanstack/react-query';
import { playlists } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import { useT } from '../../i18n';
import { useToasts } from '../../stores/toast';
import { useOffline } from '../skins/useOffline';
import { TrackList } from './TrackList';

/** Elegir una lista la reproduce con sus canciones de la biblioteca. «Sin conexión» va entera: está guardada. */
export function PlaylistRows({ search }: { search: string }) {
  const t = useT();
  const lists = useQuery({ queryKey: ['playlists'], queryFn: playlists.list }).data ?? [];
  const offline = useOffline().tracks;
  const play = async (id: number) => {
    const tracks = (await playlists.tracks(id)).filter((track) => track.ref.kind === 'local');
    if (tracks.length > 0) await queue.replace(tracks, 0);
    else useToasts.getState().push('info', 'skins.noneInList');
  };
  const saved = {
    key: 'offline',
    title: t('playlists.offline'),
    artist: t('playlists.count', { count: String(offline.length) }),
    cover: offline[0]?.coverUrl ?? null,
    play: () => void queue.replace(offline, 0),
  };
  const own = lists.map((list) => ({
    key: String(list.id),
    title: list.favorites ? t('playlists.favorites') : list.name,
    artist: t('playlists.count', { count: String(list.tracks) }),
    cover: list.coverUrl,
    play: () => void play(list.id),
  }));
  const rows = (offline.length > 0 ? [saved, ...own] : own).filter((row) => row.title.toLowerCase().includes(search.trim().toLowerCase()));
  return <TrackList rows={rows} current={-1} />;
}
