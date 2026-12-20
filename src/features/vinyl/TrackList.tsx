import { useVirtualizer } from '@tanstack/react-virtual';
import { useEffect, useRef, type CSSProperties } from 'react';
import { EmptyState } from '../../components/ui/StateView/StateView';
import styles from './catalog.module.css';

export type Row = { key: string; title: string; artist: string; play: () => void };

const ROW = 46;

/** Lista compacta y virtualizada; se desplaza hasta lo que está sonando. */
export function TrackList({ rows, current }: { rows: Row[]; current: number }) {
  const box = useRef<HTMLDivElement>(null);
  const virtual = useVirtualizer({ count: rows.length, getScrollElement: () => box.current, estimateSize: () => ROW, overscan: 6 });
  useEffect(() => {
    if (current >= 0) virtual.scrollToIndex(current, { align: 'center' });
  }, [current, virtual]);
  if (rows.length === 0) return <EmptyState />;
  return (
    <div ref={box} className={styles.scroll}>
      <ul style={{ height: virtual.getTotalSize(), '--number-width': `${String(rows.length).length + 1.5}ch` } as CSSProperties}>
        {virtual.getVirtualItems().map((item) => {
          const row = rows[item.index];
          if (!row) return null;
          return (
            <li key={row.key} style={{ transform: `translateY(${item.start}px)`, height: ROW }}>
              <button type="button" className={styles.row} aria-current={item.index === current} onClick={row.play}>
                <span className={styles.number}>{item.index + 1}.</span>
                <span>{row.title}</span>
                <small>{row.artist}</small>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
