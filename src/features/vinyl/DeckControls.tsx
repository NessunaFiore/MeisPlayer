import { Pause, Play, SkipBack, SkipForward, X } from 'lucide-react';
import { useT } from '../../i18n';
import { setSkin } from '../../services/ipc/skin';
import { closeWindow } from '../../services/ipc/window';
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
      <button type="button" className={styles.button} style={place(932, 40, 134, 38)} onClick={() => void setSkin('standard')}>
        {t('vinyl.home')}
      </button>
      <button type="button" className={styles.button} style={place(1074, 40, 40, 38)} aria-label={t('vinyl.close')} title={t('vinyl.close')} onClick={() => void closeWindow()}>
        <X size={14} aria-hidden />
      </button>
      <button type="button" className={styles.button} style={place(932, 110, 182, 58)} aria-expanded={discs} onClick={onDiscs}>
        {t('vinyl.catalog')}
      </button>
      <button type="button" className={styles.button} style={place(932, 180, 182, 58)} aria-expanded={songs} onClick={onSongs}>
        {t('library.songs')}
      </button>
      <button type="button" className={styles.button} style={place(932, 260, 54, 54)} disabled={!mine} aria-label={t('player.previous')} onClick={() => onStep(-1)}>
        <SkipBack size={14} aria-hidden />
      </button>
      <button type="button" className={`${styles.button} ${styles.play}`} style={place(990, 254, 66, 66)} aria-label={t(playing ? 'player.pause' : 'player.play')} onClick={onToggle}>
        {playing ? <Pause size={18} aria-hidden /> : <Play size={18} aria-hidden />}
      </button>
      <button type="button" className={styles.button} style={place(1060, 260, 54, 54)} disabled={!mine} aria-label={t('player.next')} onClick={() => onStep(1)}>
        <SkipForward size={14} aria-hidden />
      </button>
    </>
  );
}
