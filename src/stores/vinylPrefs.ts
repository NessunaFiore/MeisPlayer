import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export const MIN_SPIN = 0.25;
export const MAX_SPIN = 2;

type Prefs = {
  spin: number;
  setSpin: (spin: number) => void;
};

/** Velocidad de giro del disco (1 = la normal); no toca la canción. */
export const useVinylPrefs = create<Prefs>()(
  persist(
    (set) => ({
      spin: 1,
      setSpin: (spin) => set({ spin: Math.min(MAX_SPIN, Math.max(MIN_SPIN, spin)) }),
    }),
    { name: 'meis-vinyl' },
  ),
);
