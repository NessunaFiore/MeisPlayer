import type { OnlineStatus } from '../../types/generated/OnlineStatus';
import type { Request } from '../../types/generated/Request';
import { call } from './invoke';

export const online = {
  status: () => call<OnlineStatus>('online_status'),
  create: (name: string, photo: boolean) => call<null>('online_create', { name, photo }),
  join: (code: string, name: string, photo: boolean) => call<null>('online_join', { code, name, photo }),
  ask: (request: Request) => call<null>('online_ask', { request }),
  leave: () => call<null>('online_leave'),
};
