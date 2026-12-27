import { useQuery, useQueryClient } from '@tanstack/react-query';
import type { Track } from '../../types/generated/Track';
import { playlists } from '../ipc/explore';

const KEY = ['playlists', 'favorites'];

async function favoriteIds() {
  const list = (await playlists.list()).find((item) => item.favorites);
  return list ? (await playlists.tracks(list.id)).map((track) => track.id) : [];
}

/** Los favoritos, para pintar y cambiar los corazones. */
export function useFavorites() {
  const client = useQueryClient();
  // El mini reproductor es otra ventana: al volver a una, se pone al día.
  const query = useQuery({ queryKey: KEY, queryFn: favoriteIds, refetchOnWindowFocus: 'always' });
  const onFavorite = async (track: Track) => {
    const on = await playlists.toggleFavorite(track);
    client.setQueryData<string[]>(KEY, (ids = []) => (on ? [track.id, ...ids] : ids.filter((id) => id !== track.id)));
    await client.invalidateQueries({ queryKey: ['playlists'] });
  };
  return { favorites: query.data ?? [], onFavorite: (track: Track) => void onFavorite(track) };
}
