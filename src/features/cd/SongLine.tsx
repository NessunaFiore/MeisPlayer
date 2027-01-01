import { clockOf } from './clock';
import styles from './back.module.css';

type Act = { sign: string; label: string; run: () => void };
type Props = { number: number; title: string; durationMs: number | null; current?: boolean; played?: boolean; onPlay: () => void; act?: Act };

/** Una canción como en la contraportada de un disco: número, título, puntos y duración. */
export function SongLine({ number, title, durationMs, current = false, played = false, onPlay, act }: Props) {
  return (
    <div className={styles.song} data-current={current} data-played={played}>
      <button type="button" className={styles.play} title={title} aria-current={current} onClick={onPlay}>
        <span className={styles.number}>{number}</span>
        <span className={styles.name}>{title}</span>
        <span className={styles.dots} />
        <span className={styles.length}>{durationMs === null ? '' : clockOf(durationMs)}</span>
      </button>
      {act ? <button type="button" className={styles.act} aria-label={act.label} title={act.label} onClick={act.run}>{act.sign}</button> : <span className={styles.act} />}
    </div>
  );
}
