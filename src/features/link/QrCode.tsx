import icon from '../../assets/link/icon.png';
import styles from './qr.module.css';

const MARGIN = 4;
/** Módulos libres del centro, donde va el icono. */
const HOLE = 7;
const EYE = 7;

/** QR con el icono de MeisPlayer en el centro. */
export function QrCode({ rows, label }: { rows: string[]; label: string }) {
  const size = rows.length;
  const from = (size - HOLE) / 2;
  const inHole = (n: number) => n >= from && n < from + HOLE;
  const inEye = (x: number, y: number) => (y < EYE && (x < EYE || x >= size - EYE)) || (x < EYE && y >= size - EYE);
  const path = rows
    .flatMap((row, y) => [...row].map((bit, x) => (bit === '1' && !inEye(x, y) && !(inHole(x) && inHole(y)) ? `M${x} ${y}h1v1h-1z` : '')))
    .join('');
  const total = size + MARGIN * 2;
  return (
    <svg className={styles.qr} viewBox={`${-MARGIN} ${-MARGIN} ${total} ${total}`} role="img" aria-label={label}>
      <path className={styles.ink} d={path} shapeRendering="crispEdges" />
      {[[0, 0], [size - EYE, 0], [0, size - EYE]].map(([x = 0, y = 0]) => (
        <g key={`${x}-${y}`}>
          <rect className={styles.ink} x={x} y={y} width={7} height={7} rx={1.6} />
          <rect className={styles.paper} x={x + 1} y={y + 1} width={5} height={5} rx={1.2} />
          <rect className={styles.eye} x={x + 2} y={y + 2} width={3} height={3} rx={0.7} />
        </g>
      ))}
      <image href={icon} x={from + 0.4} y={from + 0.4} width={HOLE - 0.8} height={HOLE - 0.8} />
    </svg>
  );
}
