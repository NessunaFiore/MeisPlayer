import { useEffect, useRef } from 'react';
import { player } from '../../services/ipc/player';
import { usePlayer } from '../../stores/player';

const WAIT = 420;
const EVERY = 220;
const JUMP = 4000;

/** Pulsar hace `press`; mantener rebobina o adelanta la canción. */
export function useHold(by: 1 | -1, press: () => void) {
  const waiting = useRef<number>(undefined);
  const moving = useRef<number>(undefined);
  const held = useRef(false);
  const stop = () => {
    window.clearTimeout(waiting.current);
    window.clearInterval(moving.current);
  };
  useEffect(() => stop, []);
  const start = () => {
    held.current = false;
    stop();
    waiting.current = window.setTimeout(() => {
      held.current = true;
      let at = usePlayer.getState().player.positionMs;
      moving.current = window.setInterval(() => {
        const end = (usePlayer.getState().player.durationMs ?? 0) - 1000;
        at = Math.max(0, Math.min(end, at + by * JUMP));
        void player.seek(at);
      }, EVERY);
    }, WAIT);
  };
  return {
    onPointerDown: start,
    onPointerUp: stop,
    onPointerLeave: stop,
    onPointerCancel: stop,
    onClick: () => {
      if (!held.current) press();
      held.current = false;
    },
  };
}
