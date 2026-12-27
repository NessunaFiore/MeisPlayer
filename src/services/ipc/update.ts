import { call } from './invoke';
import type { UpdateInfo } from '../../types/generated/UpdateInfo';

export const updates = {
  check: () => call<UpdateInfo | null>('update_check'),
  /** Deja el instalador listo; `null` si ya se tiene la última. */
  download: () => call<UpdateInfo | null>('update_download'),
  install: () => call<null>('update_install'),
};
