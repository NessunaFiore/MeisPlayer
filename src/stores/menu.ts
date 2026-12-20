import type { LucideIcon } from 'lucide-react';
import { create } from 'zustand';

export type MenuEntry = { label: string; icon: LucideIcon; run: () => void };

type MenuState = {
  menu: { x: number; y: number; entries: MenuEntry[] } | null;
  open: (x: number, y: number, entries: MenuEntry[]) => void;
  close: () => void;
};

export const useMenu = create<MenuState>((set) => ({
  menu: null,
  open: (x, y, entries) => set({ menu: { x, y, entries } }),
  close: () => set({ menu: null }),
}));
