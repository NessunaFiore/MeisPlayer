import { isTauri } from '@tauri-apps/api/core';
import { open } from '@tauri-apps/plugin-dialog';
import type { Browser } from '../../types/generated/Browser';
import type { Profile } from '../../types/generated/Profile';
import type { SessionStatus } from '../../types/generated/SessionStatus';
import { call } from './invoke';

export const session = {
  status: () => call<SessionStatus>('session_status'),
  openLogin: () => call<null>('session_login_open'),
  importBrowser: (browser: Browser) => call<null>('session_import_browser', { browser }),
  importV5: () => call<null>('session_import_v5'),
  validate: () => call<SessionStatus>('session_validate'),
  logout: () => call<null>('session_logout'),
  profiles: () => call<Profile[]>('session_profiles'),
  selectProfile: (id: string) => call<null>('session_select_profile', { id }),
  importFile: async (): Promise<void> => {
    if (!isTauri()) return;
    const path = await open({ filters: [{ name: 'cookies.txt', extensions: ['txt'] }] });
    if (path) await call<null>('session_import_file', { path });
  },
};
