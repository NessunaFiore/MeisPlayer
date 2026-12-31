import { useQuery, useQueryClient } from '@tanstack/react-query';
import { lyrics } from '../../services/ipc/lyrics';
import type { LyricsDoc } from '../../types/generated/LyricsDoc';
import type { Track } from '../../types/generated/Track';

/** Letra de la pista; `set` sustituye la mostrada (archivo abierto, ajuste…). */
export function useLyrics(track: Track | undefined) {
  const client = useQueryClient();
  const key = ['lyrics', track?.id];
  const query = useQuery({
    queryKey: key,
    queryFn: () => (track ? lyrics.get(track) : null),
    enabled: !!track,
    retry: 1,
    staleTime: (q) => (q.state.data ? Infinity : 0),
  });
  const set = (doc: LyricsDoc | null) => client.setQueryData(key, doc);
  return { doc: query.data ?? null, loading: !!track && query.isPending, set };
}
