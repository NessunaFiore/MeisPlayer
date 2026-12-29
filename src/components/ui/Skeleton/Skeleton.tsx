import type { CSSProperties, ReactNode } from 'react';
import { useT } from '../../../i18n';
import cardStyles from '../Card/Card.module.css';
import { CardGrid } from '../CardGrid/CardGrid';
import carousel from '../Carousel/Carousel.module.css';
import cover from '../CoverImage/CoverImage.module.css';
import table from '../TrackTable/TrackTable.module.css';
import { TableHead } from '../TrackTable/TableHead';
import styles from './Skeleton.module.css';

const times = (count: number, draw: (index: number) => ReactNode) => Array.from({ length: count }, (_, index) => draw(index));
/** Anchos distintos, siempre los mismos: así parece una lista y no una rejilla. */
const vary = (index: number, from: number, to: number) => `${from + ((index * 37) % (to - from))}%`;

/** Envuelve lo que se dibuja mientras llega el contenido, sin ocupar sitio propio. */
export function Waiting({ children }: { children: ReactNode }) {
  const t = useT();
  return (
    <div className={styles.waiting} role="status" aria-label={t('state.loading')}>
      {children}
    </div>
  );
}

export function TextLine({ width }: { width: string }) {
  return <span className={styles.text} style={{ width }} aria-hidden>&nbsp;</span>;
}

export function CoverBlock({ round, className = '' }: { round?: boolean; className?: string }) {
  return <div className={`${cover.cover} ${round ? cover.round : ''} ${className} ${styles.block}`} />;
}

function CardSkeleton({ round, single, index }: { round?: boolean; single?: boolean; index: number }) {
  return (
    <div className={cardStyles.card}>
      <div className={cardStyles.art}>
        <CoverBlock round={round} />
      </div>
      <span className={cardStyles.title}><TextLine width={vary(index, 55, 90)} /></span>
      <span className={cardStyles.subtitle}>{!single && <TextLine width={vary(index, 35, 65)} />}</span>
    </div>
  );
}

/** `single`: tarjetas con solo el nombre debajo. */
export function CarouselSkeleton({ round, single }: { round?: boolean; single?: boolean }) {
  return (
    <section>
      <h2 className={carousel.title}><TextLine width="200px" /></h2>
      <div className={`${carousel.row} ${styles.still}`}>{times(12, (i) => <CardSkeleton key={i} index={i} round={round} single={single} />)}</div>
    </section>
  );
}

export function GridSkeleton({ round, count = 24 }: { round?: boolean; count?: number }) {
  return <CardGrid>{times(count, (i) => <CardSkeleton key={i} index={i} round={round} />)}</CardGrid>;
}

/** `digits`: cifras del número de fila más alto que se espera. */
type TableProps = { rows?: number; numbered?: boolean; flow?: boolean; digits?: number };

export function TableSkeleton({ rows = 16, numbered, flow, digits = 2 }: TableProps) {
  return (
    <div className={`${table.table} ${numbered ? table.numbered : ''} ${flow ? table.flow : ''}`} style={{ '--number-width': `${digits + 0.5}ch` } as CSSProperties}>
      <TableHead numbered={numbered} />
      <div className={`${table.scroller} ${styles.still}`}>
        {times(rows, (i) => (
          <div key={i} className={`${table.item} ${styles.line}`}>
            <div className={table.row}>
              {numbered && <TextLine width="60%" />}
              <CoverBlock className={table.cover} />
              <TextLine width={vary(i, 45, 90)} />
              <TextLine width={vary(i + 3, 40, 80)} />
              <TextLine width={vary(i + 6, 40, 85)} />
              <TextLine width="32px" />
            </div>
            <span className={styles.heart} />
          </div>
        ))}
      </div>
    </div>
  );
}
