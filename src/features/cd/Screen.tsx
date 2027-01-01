import { useLayoutEffect, useRef, type CSSProperties, type MouseEvent } from 'react';
import { useT } from '../../i18n';
import { player } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import type { Track } from '../../types/generated/Track';
import { clockOf } from './clock';
import { Digits } from './digits';
import styles from './walkman.module.css';

/** Lo que enseña la pantalla: canción y tiempo, artista, o canción y tiempo que falta. */
export type Shows = 'title' | 'artist' | 'left';
export const SHOWS: Shows[] = ['title', 'artist', 'left'];

const WIDE = 103;

/** Texto que se pasea si no cabe. */
function Marquee({ text }: { text: string }) {
  const line = useRef<HTMLSpanElement>(null);
  useLayoutEffect(() => {
    const el = line.current;
    if (!el) return;
    const extra = WIDE - el.offsetWidth;
    el.classList.toggle(styles.moving ?? '', extra < 0);
    el.style.setProperty('--far', `${extra}px`);
    el.style.setProperty('--time', `${2 - extra / 22}s`);
  }, [text]);
  return <div className={styles.title}><span key={text} ref={line}>{text}</span></div>;
}

type Props = { current: Track | undefined; number: number; shows: Shows; lit: boolean; loud: boolean };

export function Screen({ current, number, shows, lit, loud }: Props) {
  const t = useT();
  const position = usePlayer((s) => s.player.positionMs);
  const length = usePlayer((s) => s.player.durationMs) ?? current?.durationMs ?? 0;
  const volume = usePlayer((s) => s.player.volume);
  const shuffle = usePlayer((s) => s.queue.shuffle);
  const repeat = usePlayer((s) => s.queue.repeat);
  const mode = shuffle ? 'SHUF' : repeat === 'all' ? 'REP' : repeat === 'one' ? '1' : '';
  const seek = (event: MouseEvent<HTMLButtonElement>) => {
    const { left, width } = event.currentTarget.getBoundingClientRect();
    if (length) void player.seek((length * (event.clientX - left)) / width);
  };
  const done = length ? Math.min(100, (position / length) * 100) : 0;
  return (
    <div className={styles.screen} data-lit={lit}>
      <div className={styles.top}>
        {loud ? (
          <>
            <span>VOL</span>
            <Digits text={String(Math.round(volume * 100))} />
          </>
        ) : (
          <>
            <Digits text={String(number).padStart(2, '0')} />
            <span>{mode}</span>
            <Digits text={shows === 'left' ? `-${clockOf(Math.max(0, length - position))}` : clockOf(position)} />
          </>
        )}
      </div>
      <Marquee text={((shows === 'artist' ? current?.artists.join(', ') : current?.title) ?? '').toUpperCase()} />
      <button type="button" className={styles.line} aria-label={t('player.seek')} title={t('player.seek')} onClick={seek}>
        <i style={{ width: `${done}%` } as CSSProperties} />
      </button>
    </div>
  );
}
