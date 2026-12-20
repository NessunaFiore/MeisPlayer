import { isTauri } from '@tauri-apps/api/core';
import { open } from '@tauri-apps/plugin-dialog';
import type { Track } from '../../types/generated/Track';
import { call } from './invoke';

const pickFolder = async (): Promise<string | null> =>
  isTauri() ? await open({ directory: true }) : null;

export const library = {
  songs: () => call<Track[]>('library_songs'),
  folders: () => call<string[]>('library_folders'),
  /** Devuelve `false` si el usuario cancela. */
  addFolder: async (): Promise<boolean> => {
    const path = await pickFolder();
    if (!path) return false;
    await call<null>('library_add_folder', { path });
    return true;
  },
  removeFolder: (path: string) => call<null>('library_remove_folder', { path }),
  rescan: () => call<null>('library_rescan'),
  removeTrack: (path: string) => call<null>('library_remove_track', { path }),
  showInFolder: (path: string) => call<null>('show_in_folder', { path }),
  pickFolder,
  pickImage: async (): Promise<string | null> =>
    isTauri()
      ? await open({ filters: [{ name: 'Imagen', extensions: ['jpg', 'jpeg', 'png', 'webp', 'bmp'] }] })
      : null,
};
