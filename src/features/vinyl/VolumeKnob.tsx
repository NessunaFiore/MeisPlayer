import type { KeyboardEvent, WheelEvent } from 'react';
import { useT } from '../../i18n';
import { player } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';
import styles from './deck.module.css';
import { place } from './layout';

const STEP = 0.05;

/** La perilla pintada de volumen: se gira con la rueda o las flechas. */
export function VolumeKnob() {
  const t = useT();
  const volume = usePlayer((s) => s.player.volume);
  const turn = (step: number) => void player.setVolume(Math.min(1, Math.max(0, volume + step)));
  const wheel = (event: WheelEvent) => turn(-Math.sign(event.deltaY) * STEP);
  const keys = (event: KeyboardEvent) => {
    const step = ['ArrowUp', 'ArrowRight'].includes(event.key) ? STEP : ['ArrowDown', 'ArrowLeft'].includes(event.key) ? -STEP : 0;
    if (!step) return;
    event.preventDefault();
    turn(step);
  };
  return (
    <button
      type="button"
      role="slider"
      className={styles.knob}
      style={place(1010, 520, 52, 52)}
      aria-label={t('player.volume')}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(volume * 100)}
      title={`${t('player.volume')} ${Math.round(volume * 100)}%`}
      onWheel={wheel}
      onKeyDown={keys}
    >
      <span style={{ transform: `rotate(${volume * 270 - 135}deg)` }} />
    </button>
  );
}
