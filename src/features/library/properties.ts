import { create } from 'zustand';
import type { Track } from '../../types/generated/Track';

type State = { track: Track | null; show: (track: Track) => void; close: () => void };

export const useProperties = create<State>((set) => ({
  track: null,
  show: (track) => set({ track }),
  close: () => set({ track: null }),
}));
