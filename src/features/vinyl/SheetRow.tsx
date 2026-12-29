import { CoverImage } from '../../components/ui/CoverImage/CoverImage';
import { toneOf } from '../../hooks/tone';
import styles from './catalog.module.css';

export type Row = { key: string; title: string; artist: string; cover: string | null; play: () => void; add?: () => void };

export function SheetRow({ row, current }: { row: Row; current: boolean }) {
  return (
    <button type="button" className={styles.row} aria-current={current} title={row.title} onClick={row.play}>
      <CoverImage src={row.cover ?? undefined} tone={toneOf(row.key)} className={styles.art} />
      <span>
        <span>{row.title}</span>
        <small>{row.artist}</small>
      </span>
    </button>
  );
}
