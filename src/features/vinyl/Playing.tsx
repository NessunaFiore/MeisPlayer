import { X } from 'lucide-react';
import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { useT } from '../../i18n';
import { queue } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import type { QueueItem } from '../../types/generated/QueueItem';
import { playOrder } from '../queue/playOrder';
import { useDragOrder } from '../queue/useDragOrder';
import styles from './insert.module.css';
import { SheetRow } from './SheetRow';

const MAX_PLAYED_VISIBLE = 25;
const NEXT_PAGE_SIZE = 60;

/** Lo escuchado, lo que suena y lo que sigue; esto último se ordena arrastrando. */
export function Playing() {
  const t = useT();
  const snapshot = usePlayer((s) => s.queue);
  const { currentItemId: current, shuffle } = snapshot;
  const [nextLimit, setNextLimit] = useState(NEXT_PAGE_SIZE);
  const shown = useMemo(() => playOrder(snapshot), [snapshot]);
  const at = shown.findIndex((item) => item.itemId === current);
  const playedAll = at > 0 ? shown.slice(0, at) : [];
  const playedVisible = playedAll.length > MAX_PLAYED_VISIBLE ? playedAll.slice(-MAX_PLAYED_VISIBLE) : playedAll;
  const nextAll = at >= 0 ? shown.slice(at + 1) : shown;
  const nextVisible = nextAll.slice(0, nextLimit);
  const box = useRef<HTMLDivElement>(null);
  const now = useRef<HTMLHeadingElement>(null);
  const drag = useDragOrder(nextVisible.map((item) => item.itemId), (id, to) => void queue.move(id, at + 1 + to), 0, !shuffle && at >= 0);
  // La que suena queda arriba; para ver lo escuchado basta con subir.
  useLayoutEffect(() => {
    // Con `offsetTop`: al abrirse, la hoja está girada y sus rectángulos no valen.
    if (box.current && now.current) box.current.scrollTop = now.current.offsetTop;
  }, [current]);
  if (shown.length === 0) return <EmptyState />;

  const row = ({ itemId, track }: QueueItem, played = false) => (
    <li key={itemId} data-played={played || undefined}>
      <SheetRow
        row={{ key: track.id, title: track.title, artist: track.artists.join(', '), cover: track.coverUrl, play: () => void queue.jump(itemId) }}
        current={itemId === current}
      />
      {itemId !== current && (
        <button type="button" className={styles.act} aria-label={t('menu.remove')} title={t('menu.remove')} onClick={() => void queue.remove(itemId)}>
          <X size={16} aria-hidden />
        </button>
      )}
    </li>
  );
  const playing = shown[at];
  return (
    <div ref={box} className={styles.playing}>
      {playedVisible.length > 0 && (
        <>
          <h3 className={styles.heading}>{t('vinyl.played')}</h3>
          <ul>{playedVisible.map((item) => row(item, true))}</ul>
        </>
      )}
      {playing && (
        <>
          <h3 ref={now} className={styles.heading}>{t('vinyl.now')}</h3>
          <ul>{row(playing)}</ul>
        </>
      )}
      {nextVisible.length > 0 && (
        <>
          <h3 className={styles.heading}>{t('vinyl.next')}</h3>
          <ul {...drag}>{nextVisible.map((item) => row(item))}</ul>
          {nextAll.length > nextVisible.length && (
            <button
              type="button"
              className={styles.heading}
              onClick={() => setNextLimit((n) => n + NEXT_PAGE_SIZE)}
            >
              +{nextAll.length - nextVisible.length}
            </button>
          )}
        </>
      )}
    </div>
  );
}
