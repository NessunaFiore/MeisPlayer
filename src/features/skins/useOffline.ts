import { useQuery } from '@tanstack/react-query';
import { playlists } from '../../services/ipc/explore';
import type { Track } from '../../types/generated/Track';

const NONE: Track[] = [];

/** «Sin conexión»: canciones en línea guardadas enteras. Con un tema puesto la lista no crece. */
export function useOffline() {
  const { data, isPending } = useQuery({ queryKey: ['playlists', 'offline'], queryFn: playlists.offlineTracks, staleTime: Infinity });
  return { tracks: data ?? NONE, isPending };
}
