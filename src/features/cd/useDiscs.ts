import { useQuery } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { useT } from '../../i18n';
import { playlists } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import type { Track } from '../../types/generated/Track';
import { albumDiscs, discOf, neighbour, type Disc } from './discs';

async function ownLists() {
  const found = await playlists.list();
  const full = await Promise.all(found.map(async (list) => ({ ...list, songs: (await playlists.tracks(list.id)).filter((t) => t.ref.kind === 'local') })));
  return full.filter((list) => list.songs.length > 0);
}

/** La estantería de discos y el que está puesto. */
export function useDiscs(songs: Track[], current: Track | undefined) {
  const t = useT();
  const [chosen, setChosen] = useState<string>();
  const saved = useQuery({ queryKey: ['playlists', 'discs'], queryFn: ownLists }).data;
  const albums = useMemo(() => albumDiscs(songs), [songs]);
  const lists = useMemo<Disc[]>(
    () =>
      (saved ?? []).map((list) => ({
        key: `list:${list.id}`, title: list.favorites ? t('playlists.favorites') : list.name, artist: t('cd.homemade'), cover: null, mixed: true, tracks: list.songs,
      })),
    [saved, t],
  );
  const shelf = useMemo(() => [...albums, ...lists], [albums, lists]);
  const disc = useMemo(() => current && discOf(current, albums, lists.find((d) => d.key === chosen)), [current, albums, lists, chosen]);
  const put = (next: Disc | undefined, index = 0) => {
    if (!next) return;
    setChosen(next.key);
    void queue.replace(next.tracks, index);
  };
  const beside = (by: 1 | -1) => neighbour(shelf, disc?.key, by);
  return { albums, lists, disc, put, beside, step: (by: 1 | -1) => put(beside(by)) };
}
