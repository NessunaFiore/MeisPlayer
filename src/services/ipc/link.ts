import type { Action } from '../../types/generated/Action';
import type { LinkStatus } from '../../types/generated/LinkStatus';
import { call } from './invoke';

export const link = {
  status: () => call<LinkStatus>('link_status'),
  pair: (on: boolean) => call<null>('link_pair', { on }),
  forget: (device: string) => call<null>('link_forget', { device }),
  command: (device: string, action: Action, value?: number) => call<null>('link_command', { device, action, value: value ?? null }),
  push: (device: string) => call<null>('link_push', { device }),
  pull: (device: string) => call<null>('link_pull', { device }),
  openWrapped: (year: number) => call<number>('link_open_wrapped', { year }),
};
