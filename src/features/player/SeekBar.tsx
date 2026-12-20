import { Slider } from '../../components/ui/Slider/Slider';
import { formatTime } from '../../hooks/format';
import { useT } from '../../i18n';
import { player } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import styles from './SeekBar.module.css';

export function SeekBar() {
  const t = useT();
  const position = usePlayer((s) => s.player.positionMs);
  const duration = usePlayer((s) => s.player.durationMs ?? 0);
  return (
    <div className={styles.seek}>
      <span>{formatTime(position)}</span>
      <Slider min={0} max={duration} step={1000} value={Math.min(position, duration)} label={t('player.seek')} onChange={(ms) => void player.seek(ms)} formatValue={formatTime} />
      <span>{formatTime(duration)}</span>
    </div>
  );
}
