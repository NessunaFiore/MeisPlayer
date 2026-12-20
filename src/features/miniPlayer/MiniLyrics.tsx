import { useT } from '../../i18n';
import { usePlayer } from '../../stores/player';
import type { Track } from '../../types/generated/Track';
import { activeLine, around } from '../lyrics/timing';
import { useLyrics } from '../lyrics/useLyrics';
import styles from './MiniPlayer.module.css';

/** Cinco líneas alrededor de la que suena. */
export function MiniLyrics({ track }: { track: Track | undefined }) {
  const { doc } = useLyrics(track);
  const active = usePlayer((s) => (doc ? activeLine(doc, s.player.positionMs) : -1));
  const t = useT();
  if (!doc) return <p className={styles.noLyrics}>{t('lyrics.none')}</p>;
  return (
    <ol className={styles.lyrics}>
      {around(doc, active, 5).map((line) => (
        <li key={line.index} aria-current={line.index === active}>{line.text || '· · ·'}</li>
      ))}
    </ol>
  );
}
