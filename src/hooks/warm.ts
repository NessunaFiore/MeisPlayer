import { streaming } from '../services/ipc/warm';
import type { Track } from '../types/generated/Track';

const HOVER_MS = 400;
let timer: ReturnType<typeof setTimeout> | undefined;

/** Si el puntero se queda sobre una canción remota, su audio se va preparando. */
export const warmOnHover = (track: Track) => ({
  onPointerEnter: () => {
    clearTimeout(timer);
    if (track.ref.kind === 'stream') timer = setTimeout(() => streaming.warm(track), HOVER_MS);
  },
  onPointerLeave: () => clearTimeout(timer),
});
