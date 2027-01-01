import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import type { QueueItem } from '../../types/generated/QueueItem';
import { playOrder } from '../queue/playOrder';
import styles from './back.module.css';
import { SongLine } from './SongLine';

const PLAYED = 25;
const PAGE = 60;

/** Lo escuchado, lo que suena y lo que sigue. */
export function QueueSongs() {
  const t = useT();
  const snapshot = usePlayer((s) => s.queue);
  const [pages, setPages] = useState(1);
  const all = useMemo(() => playOrder(snapshot), [snapshot]);
  const at = all.findIndex((item) => item.itemId === snapshot.currentItemId);
  const box = useRef<HTMLDivElement>(null);
  const now = useRef<HTMLHeadingElement>(null);
  useLayoutEffect(() => {
    if (box.current && now.current) box.current.scrollTop = now.current.offsetTop;
  }, [snapshot.currentItemId]);

  const line = (item: QueueItem, index: number) => (
    <SongLine
      key={item.itemId}
      number={index + 1}
      title={item.track.title}
      durationMs={item.track.durationMs}
      current={index === at}
      played={index < at}
      onPlay={() => void queue.jump(item.itemId)}
      act={index === at ? undefined : { sign: '×', label: t('menu.remove'), run: () => void queue.remove(item.itemId) }}
    />
  );
  const from = Math.max(0, at - PLAYED);
  const end = at + 1 + pages * PAGE;
  const rest = all.length - end;
  const playing = all[at];
  return (
    <div ref={box} className={styles.rows}>
      {at > 0 && <h3 className={styles.heading}>{t('vinyl.played')}</h3>}
      {all.slice(from, Math.max(at, 0)).map((item, i) => line(item, from + i))}
      {playing && (
        <>
          <h3 ref={now} className={styles.heading}>{t('vinyl.now')}</h3>
          {line(playing, at)}
        </>
      )}
      {all.length > at + 1 && <h3 className={styles.heading}>{t('vinyl.next')}</h3>}
      {all.slice(at + 1, end).map((item, i) => line(item, at + 1 + i))}
      {rest > 0 && <button type="button" className={styles.heading} onClick={() => setPages((n) => n + 1)}>+{rest}</button>}
    </div>
  );
}
