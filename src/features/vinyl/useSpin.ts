import { useState } from 'react';

const STEP = 24;

/** Como en v5: el disco avanza un poco en cada cambio de canción, según el sentido. */
export function useSpin(index: number): number {
  const [spin, setSpin] = useState({ index, angle: 0 });
  if (spin.index !== index) {
    setSpin({ index, angle: spin.angle + (index < spin.index ? -STEP : STEP) });
  }
  return spin.angle;
}
