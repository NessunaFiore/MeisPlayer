import { useState, type CSSProperties } from 'react';
import discUrl from '../../assets/vinyl/disc.webp';
import { coverSource } from '../../services/covers';
import type { Track } from '../../types/generated/Track';
import { DiscTint } from './DiscTint';
import type { Source } from './source';
import styles from './stack.module.css';
import { useLeaving } from './useLeaving';

type Props = { stack: Track[]; selected: boolean; single: Source | null; onPick: (track: Track) => void; closing: boolean };

/** El disco real, con la portada como etiqueta. */
function Disc({ cover }: { cover: string | null }) {
  return (
    <span className={styles.disc}>
      <img src={discUrl} alt="" draggable={false} />
      <DiscTint cover={cover} />
      {cover && <img className={styles.label} src={coverSource(cover)} alt="" draggable={false} />}
    </span>
  );
}

function Face({ cover }: { cover: string | null }) {
  return <span className={styles.face}>{cover && <img src={coverSource(cover)} alt="" draggable={false} />}</span>;
}

/** Cuatro fundas en profundidad; el disco solo sale de la que se ha elegido. */
export function SleeveStack({ stack, selected, single, onPick, closing }: Props) {
  // Con una sola carátula, la funda del frente es la del álbum o la lista y no se mueve.
  const shown = stack.map((track, depth) => (depth === 0 && single ? { ...track, id: single.key, coverUrl: single.cover } : track));
  // Las del comienzo entran juntas; en cuanto cambia la del frente, cada una sigue su camino.
  const face = `${shown[0]?.id}|${selected}`;
  const [first] = useState({ face, ids: shown.map((track) => track.id) });
  const [moved, setMoved] = useState(false);
  if (!moved && face !== first.face) setMoved(true);
  const enter = (id: string) => (first.ids.includes(id) ? (moved ? 'done' : 'first') : undefined);
  const { leaving, wasOut, done } = useLeaving(shown, selected, single !== null);
  return (
    <div className={styles.stack} data-single={single !== null} data-closing={closing}>
      {shown.map((track, depth) => (
        <button
          key={track.id}
          type="button"
          className={styles.sleeve}
          style={{ '--depth': depth } as CSSProperties}
          data-depth={depth}
          data-enter={enter(track.id)}
          data-out={depth === 0 && selected}
          aria-label={`${track.title} ${track.artists.join(', ')}`.trim()}
          title={track.title}
          onClick={() => onPick(stack[depth] ?? track)}
          tabIndex={single && depth > 0 ? -1 : 0}
        >
          {depth === 0 && <Disc key={stack[0]?.id} cover={stack[0]?.coverUrl ?? null} />}
          <Face cover={track.coverUrl ?? null} />
        </button>
      ))}
      {leaving && (
        <span
          key={`out-${leaving.id}`}
          className={`${styles.sleeve} ${styles.leaving}`}
          style={{ '--depth': 0 } as CSSProperties}
          onAnimationEnd={(event) => event.target === event.currentTarget && done()}
          aria-hidden
        >
          {wasOut && <Disc cover={leaving.coverUrl ?? null} />}
          <Face cover={leaving.coverUrl ?? null} />
        </span>
      )}
    </div>
  );
}
