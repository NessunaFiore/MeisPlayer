import type { KeyboardEvent } from 'react';
import { useT } from '../../i18n';
import { player, queue } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import type { Track } from '../../types/generated/Track';
import styles from './catalog.module.css';
import { Insert } from './Insert';
import { SleeveStack } from './SleeveStack';
import { pickStack } from './stack';
import { useSource } from './useSource';
import { useBrowse } from './useBrowse';

/** Carátulas flotando junto al tocadiscos: se hojean con la rueda o las flechas. */
type Props = { songs: Track[]; current: Track | undefined; insert: boolean; closing: boolean; onClosed: () => void; leaving: boolean; onGone: () => void };

export function Catalog({ songs, current, insert, closing, onClosed, leaving, onGone }: Props) {
  const t = useT();
  const items = usePlayer((s) => s.queue.items);
  const upcomingIds = usePlayer((s) => s.queue.upcomingIds);
  const { front, step } = useBrowse(songs, current);
  const selected = front !== undefined && front.id === current?.id;
  const upcoming = selected ? upcomingIds.flatMap((id) => items.find((i) => i.itemId === id)?.track ?? []) : [];
  const pick = (track: Track) =>
    void (track.id === current?.id ? player.toggle() : queue.replace(songs, songs.findIndex((s) => s.id === track.id)));
  const source = useSource();
  const single = selected ? source : null;
  const keys = (event: KeyboardEvent) => {
    const by = ['ArrowDown', 'ArrowRight'].includes(event.key) ? 1 : ['ArrowUp', 'ArrowLeft'].includes(event.key) ? -1 : 0;
    if (!by || (event.target as Element).closest('section')) return;
    event.preventDefault();
    step(by);
  };
  return (
    <aside className={leaving ? `${styles.catalog} ${styles.leaving}` : styles.catalog} onAnimationEnd={(e) => leaving && e.target === e.currentTarget && onGone()} aria-label={t('vinyl.catalog')} onWheel={(e) => !(e.target as Element).closest('section') && step(Math.sign(e.deltaY))} onKeyDown={keys} data-tauri-drag-region>
      <SleeveStack stack={pickStack(songs, front, upcoming)} selected={selected} single={single} onPick={pick} closing={leaving} />
      {insert && <Insert songs={songs} front={front} current={current} closing={closing} onClosed={onClosed} />}
      {!insert && front && (
        <p className={styles.caption}>
          <strong>{front.title}</strong>
          <small>{front.artists.join(', ')}</small>
        </p>
      )}
    </aside>
  );
}
