import { useVirtualizer } from '@tanstack/react-virtual';
import { Heart } from 'lucide-react';
import { useEffect, useMemo, useRef, useState, type CSSProperties, type MouseEvent, type ReactNode } from 'react';
import { formatTime } from '../../../hooks/format';
import { toneOf } from '../../../hooks/tone';
import { warmOnHover } from '../../../hooks/warm';
import { useT } from '../../../i18n';
import { favoriteLabel } from '../../../services/queries/favorites';
import type { Track } from '../../../types/generated/Track';
import { CoverImage } from '../CoverImage/CoverImage';
import { IconButton } from '../IconButton/IconButton';
import { TableHead } from './TableHead';
import styles from './TrackTable.module.css';

const ROW_HEIGHT = 52;

type Props = {
  rows: Track[];
  activeId?: string;
  onPlay: (row: Track, index: number) => void;
  onMenu?: (event: MouseEvent, row: Track) => void;
  numbered?: boolean;
  /** Se desplaza con la página, sin barra propia. Solo para listas cortas. */
  flow?: boolean;
  /** Cabecera opcional que se desplaza junto con la tabla virtualizada (hero + acciones). */
  header?: ReactNode;
  favorites: string[];
  onFavorite: (row: Track) => void;
};

/** Lista virtualizada: solo existen en el DOM las filas visibles. */
export function TrackTable({ rows, activeId, onPlay, onMenu, numbered, flow, header, favorites, onFavorite }: Props) {
  const t = useT();
  const loved = useMemo(() => new Set(favorites), [favorites]);
  const scroller = useRef<HTMLDivElement>(null);
  const space = useRef<HTMLDivElement>(null);
  const [margin, setMargin] = useState(0);
  useEffect(() => {
    if (!header || !space.current) {
      setMargin(0);
      return;
    }
    const update = () => setMargin(space.current?.offsetTop ?? 0);
    update();
    const observer = new ResizeObserver(update);
    observer.observe(space.current.parentElement ?? space.current);
    return () => observer.disconnect();
  }, [header]);
  const virtual = useVirtualizer({
    count: rows.length,
    getScrollElement: () => scroller.current,
    estimateSize: () => ROW_HEIGHT,
    overscan: flow ? rows.length : 8,
    scrollMargin: margin,
  });

  return (
    <div className={`${styles.table} ${numbered ? styles.numbered : ''} ${flow ? styles.flow : ''}`} style={{ '--number-width': `${String(rows.length).length + 0.5}ch` } as CSSProperties}>
      {!header && <TableHead numbered={numbered} />}
      <div ref={scroller} className={styles.scroller}>
        {header && (
          <>
            <div className={styles.header}>{header}</div>
            <TableHead numbered={numbered} />
          </>
        )}
        <div ref={space} className={styles.space} style={{ height: virtual.getTotalSize() }}>
          {virtual.getVirtualItems().map((item) => {
            const row = rows[item.index];
            if (!row) return null;
            return (
              <div key={row.id} className={styles.item} data-active={row.id === activeId} style={{ transform: `translateY(${item.start - virtual.options.scrollMargin}px)` }} onContextMenu={(e) => onMenu?.(e, row)}>
              <button
                type="button"
                className={styles.row}
                aria-current={row.id === activeId}
                // El segundo clic de un doble clic no vuelve a empezar la canción.
                onClick={(e) => e.detail < 2 && onPlay(row, item.index)}
                {...warmOnHover(row)}
              >
                {numbered && <span className={styles.number}>{item.index + 1}</span>}
                <CoverImage src={row.coverUrl ?? undefined} tone={toneOf(row.id)} className={styles.cover} />
                <span>{row.title}</span>
                <span>{row.artists.join(', ')}</span>
                <span>{row.album}</span>
                <span>{row.durationMs ? formatTime(row.durationMs) : ''}</span>
              </button>
              <IconButton icon={Heart} label={t(favoriteLabel(loved.has(row.id)))} active={loved.has(row.id)} filled={loved.has(row.id)} onClick={() => onFavorite(row)} />
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
