import { useEffect, useRef } from 'react';
import { player } from '../../services/ipc/player';
import { useLyricsPrefs } from '../../stores/lyricsPrefs';
import { usePlayer } from '../../stores/player';
import type { LyricsDoc } from '../../types/generated/LyricsDoc';
import { activeLine, effectiveMs } from './timing';
import styles from './Lyrics.module.css';

/** La línea activa queda centrada; un clic salta a ella. */
export function LyricsLines({ doc }: { doc: LyricsDoc }) {
  const { size, align, dim } = useLyricsPrefs();
  const active = usePlayer((s) => activeLine(doc, s.player.positionMs));
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    const box = list.current;
    const line = box?.children[active] as HTMLElement | undefined;
    if (!box || !line) return;
    box.scrollTo({ top: line.offsetTop - box.clientHeight / 2 + line.clientHeight / 2, behavior: 'smooth' });
  }, [active, size]);
  return (
    <ol ref={list} className={styles.lines} style={{ fontSize: size, textAlign: align }} data-dim={dim && doc.synced}>
      {doc.lines.map((line, index) => (
        <li key={index} aria-current={index === active}>
          {line.atMs === null ? (
            <span>{line.text}</span>
          ) : (
            <button type="button" onClick={() => void player.seek(effectiveMs(line.atMs ?? 0, doc.offsetMs))}>
              {line.text || '· · ·'}
            </button>
          )}
        </li>
      ))}
    </ol>
  );
}
