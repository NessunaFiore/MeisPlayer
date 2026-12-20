import { useEffect, useRef } from 'react';
import type { PlayerStatus } from '../../types/generated/PlayerStatus';
import { needleDrop, needleLift } from './sounds';

/** La aguja suena al empezar el disco y al pausarlo; no en cada cambio de canción. */
export function useVinylSounds(status: PlayerStatus, mine: boolean) {
  const started = useRef(false);
  const previous = useRef(status);
  useEffect(() => {
    const before = previous.current;
    previous.current = status;
    if (!mine || before === status) return;
    if (status === 'playing' && !started.current) {
      started.current = true;
      needleDrop();
    } else if (status === 'paused' && before === 'playing') {
      needleLift();
    }
  }, [status, mine]);
}
