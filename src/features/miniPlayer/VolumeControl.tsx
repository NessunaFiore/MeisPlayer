import { Volume2, VolumeX } from 'lucide-react';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { useT } from '../../i18n';
import { player } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import styles from './VolumeControl.module.css';

/** Solo el icono; al pasar por encima aparece la barra, en vertical. */
export function VolumeControl() {
  const t = useT();
  const volume = usePlayer((s) => (s.player.muted ? 0 : s.player.volume));
  const muted = usePlayer((s) => s.player.muted);
  return (
    <div className={styles.volume}>
      <div className={styles.popup}>
        <input
          type="range"
          className={styles.slider}
          min={0}
          max={1}
          step={0.05}
          value={volume}
          aria-label={t('player.volume')}
          aria-orientation="vertical"
          onChange={(event) => void player.setVolume(Number(event.target.value))}
        />
      </div>
      <IconButton icon={volume === 0 ? VolumeX : Volume2} label={t('player.volume')} onClick={() => void player.setMuted(!muted)} />
    </div>
  );
}
