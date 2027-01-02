import { Pause, Play, SkipBack, SkipForward } from 'lucide-react';
import { useT } from '../../i18n';
import styles from './deck.module.css';
import { place } from './layout';

type Props = {
  discs: boolean;
  onDiscs: () => void;
  songs: boolean;
  onSongs: () => void;
  playing: boolean;
  mine: boolean;
  onToggle: () => void;
  onStep: (step: 1 | -1) => void;
};

export function DeckControls({ discs, onDiscs, songs, onSongs, playing, mine, onToggle, onStep }: Props) {
  const t = useT();
  return (
    <>
      <button type="button" className={styles.button} style={place(932, 100, 182, 44)} aria-expanded={discs} onClick={onDiscs}>
        <span>{t('vinyl.catalog')}</span>
      </button>
      <button type="button" className={styles.button} style={place(932, 152, 182, 44)} aria-expanded={songs} onClick={onSongs}>
        <span>{t('library.songs')}</span>
      </button>
      <button type="button" className={styles.button} style={place(932, 226, 54, 54)} disabled={!mine} aria-label={t('player.previous')} onClick={() => onStep(-1)}>
        <SkipBack size={18} fill="currentColor" aria-hidden />
      </button>
      <button type="button" className={`${styles.button} ${styles.play}`} style={place(990, 220, 66, 66)} aria-label={t(playing ? 'player.pause' : 'player.play')} onClick={onToggle}>
        {playing ? <Pause size={26} fill="currentColor" aria-hidden /> : <Play size={26} fill="currentColor" aria-hidden />}
      </button>
      <button type="button" className={styles.button} style={place(1060, 226, 54, 54)} disabled={!mine} aria-label={t('player.next')} onClick={() => onStep(1)}>
        <SkipForward size={18} fill="currentColor" aria-hidden />
      </button>
    </>
  );
}
