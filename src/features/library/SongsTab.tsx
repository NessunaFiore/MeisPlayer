import { Play, Shuffle } from 'lucide-react';
import { useMemo } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Select } from '../../components/ui/Select/Select';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { useUi } from '../../stores/ui';
import type { Track } from '../../types/generated/Track';
import styles from '../view.module.css';
import own from './library.module.css';
import { SongList } from './SongList';
import { SORTS, sortTracks } from './sort';

/** `all` es la biblioteca entera; `tracks`, lo que deja la búsqueda. */
export function SongsTab({ tracks, all }: { tracks: Track[]; all: Track[] }) {
  const t = useT();
  const report = useReport();
  const sort = useUi((s) => s.sort);
  const setSort = useUi((s) => s.setSort);
  const sorted = useMemo(() => sortTracks(tracks, sort), [tracks, sort]);
  const play = async (list: Track[], shuffle: boolean) => {
    await queue.setShuffle(shuffle);
    await queue.replace(list, shuffle ? Math.floor(Math.random() * list.length) : 0);
  };
  return (
    <>
      <div className={own.songsBar}>
        <div className={own.toolbar}>
          <Button variant="primary" disabled={!sorted.length} onClick={() => void report(play(sorted, false))}>
            <Play size={16} aria-hidden />
            {t('library.playAll')}
          </Button>
          <Button disabled={!all.length} onClick={() => void report(play(all, true))}>
            <Shuffle size={16} aria-hidden />
            {t('library.shuffle')}
          </Button>
          <span className={styles.muted}>{t('library.count', { count: String(all.length) })}</span>
        </div>
        <Select label={t('library.sort')} value={sort} options={SORTS.map((value) => ({ value, label: t(`library.sort.${value}`) }))} onChange={setSort} />
      </div>
      <SongList tracks={sorted} numbered />
    </>
  );
}
