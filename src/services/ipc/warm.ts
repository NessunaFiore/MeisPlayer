import type { Track } from '../../types/generated/Track';
import { call } from './invoke';

export const streaming = {
  /** Es solo un adelanto: si falla, el clic lo volverá a intentar y avisará. */
  warm: (track: Track) => void call<null>('stream_warm', { track }).catch(() => undefined),
};
