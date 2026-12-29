import { useMemo } from 'react';
import { useReport } from '../../hooks/useReport';
import { queue } from '../../services/ipc/player';
import { useUi } from '../../stores/ui';
import type { Track } from '../../types/generated/Track';
import { SongList } from './SongList';
import { SongsBar } from './SongsBar';
import { sortTracks } from './sort';

/** `all` es la biblioteca entera; `tracks`, lo que deja la búsqueda. */
export function SongsTab({ tracks, all }: { tracks: Track[]; all: Track[] }) {
  const report = useReport();
  const sort = useUi((s) => s.sort);
  const sorted = useMemo(() => sortTracks(tracks, sort), [tracks, sort]);
  const play = async (list: Track[], shuffle: boolean) => {
    await queue.setShuffle(shuffle);
    await queue.replace(list, shuffle ? Math.floor(Math.random() * list.length) : 0);
  };
  return (
    <>
      <SongsBar
        total={all.length}
        onPlay={sorted.length ? () => void report(play(sorted, false)) : undefined}
        onShuffle={all.length ? () => void report(play(all, true)) : undefined}
      />
      <SongList tracks={sorted} numbered />
    </>
  );
}
