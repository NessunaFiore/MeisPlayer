import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export const MIN_SPIN = 0.25;
export const MAX_SPIN = 2;

type Prefs = {
  spin: number;
  setSpin: (spin: number) => void;
  /** Disco del color de la portada en vez de negro. */
  colored: boolean;
  toggleColor: () => void;
};

/** Velocidad de giro del disco (1 = la normal); no toca la canción. */
export const useVinylPrefs = create<Prefs>()(
  persist(
    (set) => ({
      spin: 1,
      setSpin: (spin) => set({ spin: Math.min(MAX_SPIN, Math.max(MIN_SPIN, spin)) }),
      colored: false,
      toggleColor: () => set((state) => ({ colored: !state.colored })),
    }),
    { name: 'meis-vinyl' },
  ),
);
