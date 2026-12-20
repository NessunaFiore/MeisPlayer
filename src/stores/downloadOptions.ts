import { create } from 'zustand';
import type { DownloadOptions } from '../types/generated/DownloadOptions';

type State = {
  /** Lo elegido desde la última descarga; el backend guarda el resto. */
  changed: Partial<DownloadOptions>;
  change: (patch: Partial<DownloadOptions>) => void;
};

export const useDownloadOptions = create<State>((set, get) => ({
  changed: {},
  change: (patch) => set({ changed: { ...get().changed, ...patch } }),
}));
