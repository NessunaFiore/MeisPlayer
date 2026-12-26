import type { PartyStatus } from '../../types/generated/PartyStatus';
import { call } from './invoke';

export const party = {
  status: () => call<PartyStatus>('party_status'),
  start: () => call<null>('party_start'),
  stop: () => call<null>('party_stop'),
  /** Abre la party de un dispositivo vinculado. */
  open: (device: string) => call<null>('party_open', { device }),
};
