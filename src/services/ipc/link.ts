import type { LinkStatus } from '../../types/generated/LinkStatus';
import { call } from './invoke';

export const link = {
  status: () => call<LinkStatus>('link_status'),
  pair: (on: boolean) => call<null>('link_pair', { on }),
  forget: (device: string) => call<null>('link_forget', { device }),
  push: (device: string) => call<null>('link_push', { device }),
  pull: (device: string) => call<null>('link_pull', { device }),
  openWrapped: (year: number) => call<number>('link_open_wrapped', { year }),
};
