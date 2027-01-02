import { useQuery } from '@tanstack/react-query';
import { useEffect, useMemo, useRef, useState } from 'react';
import { useT } from '../../i18n';
import { playlists } from '../../services/ipc/explore';
import { queue } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import type { Track } from '../../types/generated/Track';
import { anotherDisc, discEnded } from './discEnd';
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
  /** Otro disco cualquiera, desde una canción cualquiera. */
  const surprise = () => {
    const next = anotherDisc(shelf, disc?.key, Math.random());
    put(next, Math.floor(Math.random() * (next?.tracks.length ?? 0)));
  };
  const latest = useRef(surprise);
  latest.current = surprise;
  useEffect(() => usePlayer.subscribe((now, before) => discEnded(before, now) && latest.current()), []);
  const beside = (by: 1 | -1) => neighbour(shelf, disc?.key, by);
  return { albums, lists, disc, put, surprise, beside, step: (by: 1 | -1) => put(beside(by)) };
}
