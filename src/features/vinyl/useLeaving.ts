import { useState } from 'react';
import type { Track } from '../../types/generated/Track';

/** Recuerda la carátula que deja el frente para animar cómo se guarda y se va. */
export function useLeaving(stack: Track[], selected: boolean, single: boolean) {
  const front = stack[0];
  const [seen, setSeen] = useState({ front, selected, single, leaving: undefined as Track | undefined, out: false });
  if (seen.front?.id !== front?.id || seen.selected !== selected || seen.single !== single) {
    // Al cambiar de modo la carátula solo cambia de tamaño: no se cae.
    const stays = seen.single !== single || stack.some((s) => s.id === seen.front?.id);
    setSeen({ front, selected, single, leaving: stays ? undefined : seen.front, out: seen.selected });
  }
  const done = () => setSeen((now) => ({ ...now, leaving: undefined }));
  return { leaving: seen.leaving, wasOut: seen.out, done };
}
