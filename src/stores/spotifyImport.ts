import type { QueryClient } from '@tanstack/react-query';
import { create } from 'zustand';
import { subscribe } from '../services/ipc/events';
import { spotifyImport } from '../services/ipc/spotifyImport';
import type { SpotifyPlaylist } from '../types/generated/SpotifyPlaylist';
import { useToasts } from './toast';

export type ImportProgress = { done: number; total: number };

type SpotifyImportState = {
  busyId: string | null;
  busyName: string | null;
  progress: ImportProgress | null;
  queuedIds: string[];
  run: (lists: SpotifyPlaylist[], client: QueryClient, onError: (error: unknown) => void) => Promise<void>;
};

/** Cola global de importación de Spotify: sobrevive al salir de Ajustes y bloquea cargas paralelas. */
export const useSpotifyImport = create<SpotifyImportState>((set, get) => ({
  busyId: null,
  busyName: null,
  progress: null,
  queuedIds: [],
  run: async (lists, client, onError) => {
    if (get().busyId !== null || lists.length === 0) return;
    const stop = subscribe<ImportProgress>('spotify://import', (progress) => set({ progress }));
    try {
      for (let i = 0; i < lists.length; i++) {
        const list = lists[i];
        if (!list) continue;
        set({
          busyId: list.id,
          busyName: list.name,
          progress: null,
          queuedIds: lists.slice(i + 1).map((item) => item.id),
        });
        try {
          const { found, total } = await spotifyImport.import(list.id, list.name, list.coverUrl);
          useToasts.getState().push('info', 'spotify.imported', { found: String(found), total: String(total) });
          await client.invalidateQueries({ queryKey: ['playlists'] });
          await client.invalidateQueries({ queryKey: ['downloads', 'history'] });
        } catch (error) {
          onError(error);
        }
      }
    } finally {
      stop();
      set({ busyId: null, busyName: null, progress: null, queuedIds: [] });
    }
  },
}));
