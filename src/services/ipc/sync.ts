import type { ResumeOffer } from '../../types/generated/ResumeOffer';
import type { SyncStatus } from '../../types/generated/SyncStatus';
import { call } from './invoke';

export const sync = {
  status: () => call<SyncStatus>('sync_status'),
  now: () => call<null>('sync_now'),
  offer: () => call<ResumeOffer | null>('sync_offer'),
  answer: (play: boolean) => call<null>('sync_answer', { play }),
  create: () => call<null>('sync_create'),
  join: (link: string) => call<null>('sync_join', { link }),
  link: () => call<string>('sync_link'),
  qr: () => call<string[]>('sync_qr'),
  leave: () => call<null>('sync_leave'),
};
