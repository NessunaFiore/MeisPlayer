import { useQuery } from '@tanstack/react-query';
import { playlists } from '../../services/ipc/explore';
import { usePlayer } from '../../stores/player';
import { singleSource, type CoverList, type Source } from './source';

async function coverLists(): Promise<CoverList[]> {
  const own = (await playlists.list()).filter((p) => p.coverUrl?.includes('/list/'));
  return Promise.all(
    own.map(async (p) => ({ id: p.id, cover: p.coverUrl ?? '', trackIds: (await playlists.tracks(p.id)).map((t) => t.id) })),
  );
}

export function useSource(): Source | null {
  const items = usePlayer((s) => s.queue.items);
  const lists = useQuery({ queryKey: ['playlists', 'covers'], queryFn: coverLists }).data;
  return singleSource(items.map((i) => i.track), lists ?? []);
}
