import { useMemo, useState, type KeyboardEvent } from 'react';
import { useT } from '../../i18n';
import { player, queue } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import type { Track } from '../../types/generated/Track';
import styles from './catalog.module.css';
import { SleeveStack } from './SleeveStack';
import { pickStack } from './stack';
import { useSource } from './useSource';

type Props = {
  songs: Track[];
  current: Track | undefined;
  front: Track | undefined;
  onStep: (by: number) => void;
  /** La hoja de canciones cuelga debajo: al entrar y al irse le hace sitio. */
  below: boolean;
  leaving: boolean;
  onGone: () => void;
};

/** Carátulas junto al tocadiscos: se hojean con la rueda o las flechas. */
export function Shelf({ songs, current, front, onStep, below, leaving, onGone }: Props) {
  const t = useT();
  const items = usePlayer((s) => s.queue.items);
  const upcomingIds = usePlayer((s) => s.queue.upcomingIds);
  const source = useSource();
  const [pushed] = useState(below);
  const selected = front !== undefined && front.id === current?.id;
  // Con índice: buscar una a una en bibliotecas grandes detenía la ventana.
  const upcoming = useMemo(() => {
    if (!selected) return [];
    const byId = new Map(items.map((i) => [i.itemId, i.track]));
    return upcomingIds.flatMap((id) => byId.get(id) ?? []);
  }, [selected, items, upcomingIds]);
  const pick = (track: Track) =>
    void (track.id === current?.id ? player.toggle() : queue.replace(songs, songs.findIndex((s) => s.id === track.id)));
  const keys = (event: KeyboardEvent) => {
    const by = ['ArrowDown', 'ArrowRight'].includes(event.key) ? 1 : ['ArrowUp', 'ArrowLeft'].includes(event.key) ? -1 : 0;
    if (!by) return;
    event.preventDefault();
    onStep(by);
  };
  return (
    <div
      className={leaving ? `${styles.shelf} ${styles.leaving}` : styles.shelf}
      role="group"
      aria-label={t('vinyl.catalog')}
      data-pushed={pushed}
      data-below={below}
      onAnimationEnd={(e) => leaving && e.target === e.currentTarget && onGone()}
      onWheel={(e) => onStep(Math.sign(e.deltaY))}
      onKeyDown={keys}
      data-drag
    >
      <SleeveStack stack={pickStack(songs, front, upcoming)} selected={selected} single={selected ? source : null} onPick={pick} closing={leaving} />
      {!below && front && (
        <p className={styles.caption}>
          <strong>{front.title}</strong>
          <small>{front.artists.join(', ')}</small>
        </p>
      )}
    </div>
  );
}
