import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export type Align = 'left' | 'center' | 'right';

type Prefs = { size: number; align: Align; dim: boolean; change: (patch: Partial<Omit<Prefs, 'change'>>) => void };

export const MIN_SIZE = 12;
export const MAX_SIZE = 40;

/** Cómo se ve la letra; se recuerda entre sesiones. */
export const useLyricsPrefs = create<Prefs>()(
  persist((set) => ({ size: 18, align: 'center', dim: true, change: (patch) => set(patch) }), {
    name: 'meis-lyrics',
  }),
);
