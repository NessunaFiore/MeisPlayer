import { call } from './invoke';
import type { UpdateInfo } from '../../types/generated/UpdateInfo';

export const updates = {
  check: () => call<UpdateInfo | null>('update_check'),
  install: () => call<null>('update_install'),
};
