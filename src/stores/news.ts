import { create } from 'zustand';
import { persist } from 'zustand/middleware';

/** Versión con novedades que contar. Solo cambia cuando hay algo nuevo que explorar. */
export const NEWS = '7.0';

type News = {
  /** Últimas novedades ya contadas en este equipo. */
  seen: string | null;
  /** Se pidió ver los temas: Configuración los abre desplegados. */
  themes: boolean;
  markSeen: () => void;
  showThemes: (themes: boolean) => void;
};

export const useNews = create<News>()(
  persist(
    (set) => ({
      seen: null,
      themes: false,
      markSeen: () => set({ seen: NEWS }),
      showThemes: (themes) => set({ themes }),
    }),
    { name: 'meis-news', partialize: ({ seen }) => ({ seen }) },
  ),
);
