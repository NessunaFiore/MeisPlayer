import volumeUrl from '../../assets/vinyl/knob-volume.webp';
import { useT } from '../../i18n';
import { player } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import styles from './deck.module.css';
import { Knob } from './Knob';
import { place } from './layout';

/** Volumen, con su rótulo dibujado como texto. */
export function DeckKnobs() {
  const t = useT();
  const volume = usePlayer((s) => s.player.volume);
  return (
    <>
      <span className={styles.engraved} style={place(976, 505, 120, 19)}>{t('player.volume')}</span>
      <Knob image={volumeUrl} center={[1036, 545]} value={volume} label={t('player.volume')} text={`${Math.round(volume * 100)}%`} onChange={(v) => void player.setVolume(v)} />
    </>
  );
}
