import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export const BANDS = [60, 230, 910, 3600, 14000] as const;
export const MAX_GAIN = 12;

export const PRESETS = {
  flat: [0, 0, 0, 0, 0],
  bass: [7, 4, 0, 0, 0],
  treble: [0, 0, 0, 4, 6],
  vocal: [-2, 0, 4, 3, 0],
  rock: [5, 2, -2, 2, 5],
  pop: [-1, 2, 4, 2, -1],
} satisfies Record<string, number[]>;

type State = { gains: number[]; setGains: (gains: number[]) => void };

/** Ganancia en dB de cada banda; se recuerda entre sesiones. */
export const useEqualizer = create<State>()(
  persist((set) => ({ gains: [...PRESETS.flat], setGains: (gains) => set({ gains: [...gains] }) }), {
    name: 'meis-equalizer',
  }),
);
