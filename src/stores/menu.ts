import type { LucideIcon } from 'lucide-react';
import { create } from 'zustand';

/** `filled`: icono relleno, para lo que ya está puesto. `unless`: se oculta si al abrir el menú resulta cierto. */
export type MenuEntry = { label: string; icon: LucideIcon; run: () => void; filled?: boolean; unless?: () => Promise<boolean> };

type MenuState = {
  menu: { x: number; y: number; entries: MenuEntry[] } | null;
  open: (x: number, y: number, entries: MenuEntry[]) => void;
  close: () => void;
};

/** Si no se puede saber, la opción se muestra. */
async function visible(entries: MenuEntry[]) {
  const hidden = await Promise.all(entries.map((entry) => entry.unless?.().catch(() => false)));
  return entries.filter((_, index) => !hidden[index]);
}

export const useMenu = create<MenuState>((set) => ({
  menu: null,
  open: (x, y, entries) => {
    if (!entries.some((entry) => entry.unless)) return set({ menu: { x, y, entries } });
    void visible(entries).then((shown) => set({ menu: { x, y, entries: shown } }));
  },
  close: () => set({ menu: null }),
}));
