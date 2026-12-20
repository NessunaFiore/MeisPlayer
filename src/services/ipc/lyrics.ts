import { isTauri } from '@tauri-apps/api/core';
import { open } from '@tauri-apps/plugin-dialog';
import type { LyricsDoc } from '../../types/generated/LyricsDoc';
import type { Track } from '../../types/generated/Track';
import { call } from './invoke';

export const lyrics = {
  get: (track: Track) => call<LyricsDoc | null>('lyrics_get', { track }),
  search: (track: Track) => call<LyricsDoc | null>('lyrics_search', { track }),
  save: (track: Track, doc: LyricsDoc) => call<null>('lyrics_save', { track, doc }),
  importBytes: async (track: Track, file: Blob) =>
    call<LyricsDoc>('lyrics_import_bytes', {
      track,
      data: Array.from(new Uint8Array(await file.arrayBuffer())),
    }),
  /** `null` si el usuario cancela. */
  importFile: async (track: Track): Promise<LyricsDoc | null> => {
    if (!isTauri()) return null;
    const path = await open({ filters: [{ name: 'LRC', extensions: ['lrc', 'txt'] }] });
    return path ? call<LyricsDoc>('lyrics_import', { track, path }) : null;
  },
};
