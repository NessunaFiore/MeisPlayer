import { useQuery } from '@tanstack/react-query';
import { playlists } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import { useT } from '../../i18n';
import { TrackList } from './TrackList';

/** Elegir una lista la reproduce con sus canciones de la biblioteca. */
export function PlaylistRows({ search }: { search: string }) {
  const t = useT();
  const lists = useQuery({ queryKey: ['playlists'], queryFn: playlists.list }).data ?? [];
  const play = async (id: number) => {
    const tracks = (await playlists.tracks(id)).filter((track) => track.ref.kind === 'local');
    if (tracks.length > 0) await queue.replace(tracks, 0);
  };
  const rows = lists.map((list) => ({
    key: String(list.id),
    title: list.favorites ? t('playlists.favorites') : list.name,
    artist: t('playlists.count', { count: String(list.tracks) }),
    cover: list.coverUrl,
    play: () => void play(list.id),
  })).filter((row) => row.title.toLowerCase().includes(search.trim().toLowerCase()));
  return <TrackList rows={rows} current={-1} />;
}
