import { useVirtualizer } from '@tanstack/react-virtual';
import { useRef, type CSSProperties, type MouseEvent } from 'react';
import { formatTime } from '../../../hooks/format';
import { toneOf } from '../../../hooks/tone';
import { warmOnHover } from '../../../hooks/warm';
import { useT } from '../../../i18n';
import type { Track } from '../../../types/generated/Track';
import { CoverImage } from '../CoverImage/CoverImage';
import styles from './TrackTable.module.css';

const ROW_HEIGHT = 52;

type Props = {
  rows: Track[];
  activeId?: string;
  onPlay: (row: Track, index: number) => void;
  onMenu?: (event: MouseEvent, row: Track) => void;
  numbered?: boolean;
};

/** Lista virtualizada: solo existen en el DOM las filas visibles. */
export function TrackTable({ rows, activeId, onPlay, onMenu, numbered }: Props) {
  const t = useT();
  const scroller = useRef<HTMLDivElement>(null);
  const virtual = useVirtualizer({
    count: rows.length,
    getScrollElement: () => scroller.current,
    estimateSize: () => ROW_HEIGHT,
    overscan: 8,
  });

  return (
    <div className={`${styles.table} ${numbered ? styles.numbered : ''}`} style={{ '--number-width': `${String(rows.length).length + 0.5}ch` } as CSSProperties}>
      <div className={`${styles.row} ${styles.head}`}>
        {numbered && <span>#</span>}
        <span />
        <span>{t('table.title')}</span>
        <span>{t('table.artist')}</span>
        <span>{t('table.album')}</span>
        <span>{t('table.duration')}</span>
      </div>
      <div ref={scroller} className={styles.scroller}>
        <div className={styles.space} style={{ height: virtual.getTotalSize() }}>
          {virtual.getVirtualItems().map((item) => {
            const row = rows[item.index];
            if (!row) return null;
            return (
              <button
                key={row.id}
                type="button"
                className={`${styles.row} ${styles.item}`}
                aria-current={row.id === activeId}
                style={{ transform: `translateY(${item.start}px)` }}
                onDoubleClick={() => onPlay(row, item.index)}
                onKeyDown={(e) => e.key === 'Enter' && onPlay(row, item.index)}
                onContextMenu={(e) => onMenu?.(e, row)}
                {...warmOnHover(row)}
              >
                {numbered && <span className={styles.number}>{item.index + 1}</span>}
                <CoverImage src={row.coverUrl ?? undefined} tone={toneOf(row.id)} className={styles.cover} />
                <span>{row.title}</span>
                <span>{row.artists.join(', ')}</span>
                <span>{row.album}</span>
                <span>{row.durationMs ? formatTime(row.durationMs) : ''}</span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
