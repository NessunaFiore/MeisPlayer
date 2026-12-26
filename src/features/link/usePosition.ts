import { useEffect, useState } from 'react';
import type { Playback } from '../../types/generated/Playback';

/** El teléfono informa cada pocos segundos: entre medias el tiempo avanza solo. */
export function usePosition(playback: Pick<Playback, 'playing' | 'positionMs'> & { durationMs?: number | null }): number {
  const [extra, setExtra] = useState(0);
  useEffect(() => {
    setExtra(0);
    if (!playback.playing) return;
    const from = performance.now();
    const timer = setInterval(() => setExtra(performance.now() - from), 500);
    return () => clearInterval(timer);
  }, [playback]);
  const now = playback.positionMs + extra;
  return playback.durationMs ? Math.min(now, playback.durationMs) : now;
}
