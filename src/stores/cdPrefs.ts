import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export const BODIES = 5;

type Prefs = {
  /** Color del walkman, de 0 a BODIES - 1. */
  body: number;
  /** Si se ve la caja del disco. */
  open: boolean;
  /** Ya se contó cómo se gira y se abre la caja. */
  hinted: boolean;
  nextBody: () => void;
  toggleCase: () => void;
  hint: () => void;
};

/** El walkman se abre como se dejó. */
export const useCdPrefs = create<Prefs>()(
  persist(
    (set) => ({
      body: 0,
      open: true,
      hinted: false,
      nextBody: () => set(({ body }) => ({ body: (body + 1) % BODIES })),
      toggleCase: () => set(({ open }) => ({ open: !open })),
      hint: () => set({ hinted: true }),
    }),
    { name: 'meis-cd' },
  ),
);
