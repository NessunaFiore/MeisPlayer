import { useVirtualizer } from '@tanstack/react-virtual';
import { Plus } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { useT } from '../../i18n';
import styles from './catalog.module.css';
import { SheetRow, type Row } from './SheetRow';
import sheet from './insert.module.css';

const ROW = 46;

/** Lista compacta y virtualizada; se desplaza hasta lo que está sonando. */
export function TrackList({ rows, current }: { rows: Row[]; current: number }) {
  const t = useT();
  const box = useRef<HTMLDivElement>(null);
  const virtual = useVirtualizer({ count: rows.length, getScrollElement: () => box.current, estimateSize: () => ROW, overscan: 6 });
  useEffect(() => {
    if (current >= 0) virtual.scrollToIndex(current, { align: 'center' });
  }, [current, virtual]);
  if (rows.length === 0) return <EmptyState />;
  return (
    <div ref={box} className={styles.scroll}>
      <ul style={{ height: virtual.getTotalSize() }}>
        {virtual.getVirtualItems().map((item) => {
          const row = rows[item.index];
          if (!row) return null;
          return (
            <li key={row.key} style={{ transform: `translateY(${item.start}px)`, height: ROW }}>
              <SheetRow row={row} current={item.index === current} />
              {row.add && (
                <button type="button" className={sheet.act} aria-label={t('menu.addToQueue')} title={t('menu.addToQueue')} onClick={row.add}>
                  <Plus size={16} aria-hidden />
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
