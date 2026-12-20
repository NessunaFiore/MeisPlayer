import { Minus, Pause, Play, SkipBack, SkipForward, X } from 'lucide-react';
import { useT } from '../../i18n';
import { setSkin } from '../../services/ipc/skin';
import { closeWindow, minimizeWindow } from '../../services/ipc/window';
import styles from './deck.module.css';
import { place } from './layout';

type Props = {
  catalog: boolean;
  insert: boolean;
  onInsert: () => void;
  playing: boolean;
  mine: boolean;
  onCatalog: () => void;
  onToggle: () => void;
  onStep: (step: 1 | -1) => void;
};

export function DeckControls({ catalog, insert, onInsert, playing, mine, onCatalog, onToggle, onStep }: Props) {
  const t = useT();
  return (
    <>
      <button type="button" className={styles.button} style={place(1046, 40, 40, 38)} aria-label={t('vinyl.minimize')} title={t('vinyl.minimize')} onClick={() => void minimizeWindow()}>
        <Minus size={14} aria-hidden />
      </button>
      <button type="button" className={styles.button} style={place(1092, 40, 40, 38)} aria-label={t('vinyl.close')} title={t('vinyl.close')} onClick={() => void closeWindow()}>
        <X size={14} aria-hidden />
      </button>
      <button type="button" className={styles.button} style={place(950, 110, 182, 58)} aria-expanded={catalog} onClick={onCatalog}>
        {t('vinyl.catalog')}
      </button>
      <button type="button" className={styles.button} style={place(950, 180, 182, 58)} onClick={() => void setSkin('standard')}>
        {t('vinyl.home')}
      </button>
      <button type="button" className={styles.button} style={place(950, 340, 182, 58)} aria-expanded={insert} onClick={onInsert}>
        {t('player.queue')}
      </button>
      <button type="button" className={styles.button} style={place(950, 260, 54, 54)} disabled={!mine} aria-label={t('player.previous')} onClick={() => onStep(-1)}>
        <SkipBack size={14} aria-hidden />
      </button>
      <button type="button" className={`${styles.button} ${styles.play}`} style={place(1008, 254, 66, 66)} aria-label={t(playing ? 'player.pause' : 'player.play')} onClick={onToggle}>
        {playing ? <Pause size={18} aria-hidden /> : <Play size={18} aria-hidden />}
      </button>
      <button type="button" className={styles.button} style={place(1078, 260, 54, 54)} disabled={!mine} aria-label={t('player.next')} onClick={() => onStep(1)}>
        <SkipForward size={14} aria-hidden />
      </button>
    </>
  );
}
