import { useQuery, useQueryClient } from '@tanstack/react-query';
import { playlists } from '../../services/ipc/explore';
import type { Track } from '../../types/generated/Track';

export function useFavorite(track: Track | undefined) {
  const client = useQueryClient();
  const key = ['favorite', track?.id];
  const query = useQuery({
    queryKey: key,
    enabled: !!track,
    queryFn: async () => {
      const list = (await playlists.list()).find((item) => item.favorites);
      if (!list) return false;
      return (await playlists.tracks(list.id)).some((item) => item.id === track?.id);
    },
  });
  const toggle = async () => {
    if (track) client.setQueryData(key, await playlists.toggleFavorite(track));
  };
  return { favorite: query.data ?? false, toggle };
}
