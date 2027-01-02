import type { Track } from '../../types/generated/Track';
import styles from './catalog.module.css';
import { Insert } from './Insert';
import { Shelf } from './Shelf';
import { useBrowse } from './useBrowse';
import type { usePanel } from './usePanel';

type Panel = ReturnType<typeof usePanel>;

/** Lo que hay junto al tocadiscos: los discos arriba y, debajo o a solas, la hoja de canciones. */
export function Catalog({ songs, sleeves, current, discs, sheet }: { songs: Track[]; sleeves: Track[]; current: Track | undefined; discs: Panel; sheet: Panel }) {
  const { front, step } = useBrowse(sleeves, current);
  return (
    <aside className={styles.catalog} data-drag>
      {discs.mounted && <Shelf songs={sleeves} current={current} front={front} onStep={step} below={sheet.mounted} leaving={!discs.open} onGone={discs.gone} />}
      {sheet.mounted && <Insert songs={songs} cover={discs.open ? front : (current ?? front)} current={current} alone={!discs.mounted} closing={!sheet.open} onClosed={sheet.gone} />}
    </aside>
  );
}
