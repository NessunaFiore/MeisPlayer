import { call } from './invoke';

export const autostart = {
  get: () => call<boolean>('autostart_get'),
  set: (enabled: boolean) => call<null>('autostart_set', { enabled }),
};
