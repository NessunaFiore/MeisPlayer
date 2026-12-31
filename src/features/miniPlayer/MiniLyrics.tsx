import { useEffect, useRef, useState } from 'react';
import { useT } from '../../i18n';
import { usePlayer } from '../../stores/player';
import type { Track } from '../../types/generated/Track';
import { activeLine, around } from '../lyrics/timing';
import { useLyrics } from '../lyrics/useLyrics';
import styles from './MiniPlayer.module.css';

const LINE_HEIGHT_PX = 28;

/** Adapta el número de líneas visibles a la altura real de la ventana flotante. */
export function MiniLyrics({ track }: { track: Track | undefined }) {
  const { doc } = useLyrics(track);
  const active = usePlayer((s) => (doc ? activeLine(doc, s.player.positionMs) : -1));
  const t = useT();
  const listRef = useRef<HTMLOListElement>(null);
  const [count, setCount] = useState(5);

  useEffect(() => {
    const el = listRef.current;
    if (!el) return;
    const update = () => {
      const fit = Math.max(5, Math.floor(el.clientHeight / LINE_HEIGHT_PX));
      setCount(fit % 2 === 0 ? fit - 1 : fit);
    };
    update();
    const observer = new ResizeObserver(update);
    observer.observe(el);
    return () => observer.disconnect();
  }, [doc]);

  if (!doc) return <p className={styles.noLyrics}>{t('lyrics.none')}</p>;
  return (
    <ol ref={listRef} className={styles.lyrics}>
      {around(doc, active, count).map((line) => (
        <li key={line.index} aria-current={line.index === active}>{line.text || '· · ·'}</li>
      ))}
    </ol>
  );
}
