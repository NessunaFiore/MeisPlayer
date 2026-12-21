import pitchUrl from '../../assets/vinyl/knob-pitch.webp';
import volumeUrl from '../../assets/vinyl/knob-volume.webp';
import { useT } from '../../i18n';
import { player } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import { MAX_SPIN, MIN_SPIN, useVinylPrefs } from '../../stores/vinylPrefs';
import styles from './deck.module.css';
import { Knob } from './Knob';
import { place } from './layout';
import { switchClick } from './sounds';

/** Volumen y velocidad de giro, con sus rótulos dibujados como texto. */
export function DeckKnobs() {
  const t = useT();
  const volume = usePlayer((s) => s.player.volume);
  const { spin, setSpin, colored, toggleColor } = useVinylPrefs();
  const range = MAX_SPIN - MIN_SPIN;
  const flip = () => {
    switchClick();
    toggleColor();
  };
  return (
    <>
      <button type="button" role="switch" className={styles.switch} style={place(1003, 462, 66, 30)} aria-checked={colored} aria-label={t('vinyl.color')} title={t('vinyl.color')} onClick={flip}>
        <span>Off</span>
        <span>On</span>
      </button>
      <span className={styles.engraved} style={place(976, 505, 120, 19)}>{t('player.volume')}</span>
      <Knob image={volumeUrl} center={[1036, 545]} value={volume} label={t('player.volume')} text={`${Math.round(volume * 100)}%`} onChange={(v) => void player.setVolume(v)} />
      <span className={styles.engraved} style={place(976, 576, 120, 19)}>Pitch</span>
      <Knob image={pitchUrl} center={[1037, 614]} value={(spin - MIN_SPIN) / range} label={t('vinyl.spin')} text={`${spin.toFixed(2)}x`} onChange={(v) => setSpin(MIN_SPIN + v * range)} />
      <span className={styles.engraved} style={place(990, 633, 46, 19)}>Min</span>
      <span className={styles.engraved} style={place(1038, 633, 46, 19)}>Max</span>
    </>
  );
}
