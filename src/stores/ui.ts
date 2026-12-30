import { create } from 'zustand';
import type { ViewId } from '../app/navigation';
import type { Sort } from '../features/library/sort';
import type { Collection } from '../types/generated/Collection';

export type Preview = 'data' | 'loading' | 'empty' | 'error';
export type PanelTab = 'queue' | 'lyrics';

export type LibraryTab = 'songs' | 'albums' | 'artists' | 'playlists';

type UiState = {
  libraryTab: LibraryTab;
  /** Álbum o artista abierto en la biblioteca. */
  group: string | null;
  librarySearch: string;
  setLibrarySearch: (value: string) => void;
  showLibrary: (tab: LibraryTab, group?: string | null) => void;
  sort: Sort;
  setSort: (sort: Sort) => void;
  view: ViewId;
  /** Última vista activa dentro de Explorar (inicio o resultados de búsqueda). */
  exploreView: 'explore' | 'search';
  panel: PanelTab | null;
  query: string;
  preview: Preview;
  /** Colecciones abiertas dentro de la vista actual. */
  opened: Collection[];
  openedByView: Partial<Record<ViewId, Collection[]>>;
  open: (collection: Collection) => void;
  back: () => void;
  clearOpened: () => void;
  navigate: (view: ViewId) => void;
  togglePanel: (tab: PanelTab) => void;
  closePanel: () => void;
  setQuery: (query: string) => void;
  setPreview: (preview: Preview) => void;
};

export const useUi = create<UiState>((set) => ({
  libraryTab: 'songs',
  group: null,
  librarySearch: '',
  setLibrarySearch: (librarySearch) => set({ librarySearch }),
  showLibrary: (libraryTab, group = null) =>
    set((state) => ({
      view: 'library',
      opened: state.openedByView.library ?? [],
      libraryTab,
      group,
    })),
  sort: 'titleAsc',
  setSort: (sort) => set({ sort }),
  view: 'explore',
  exploreView: 'explore',
  panel: null,
  query: '',
  preview: 'data',
  opened: [],
  openedByView: {},
  open: (collection) =>
    set((state) => {
      const next = [...state.opened, collection];
      return { opened: next, openedByView: { ...state.openedByView, [state.view]: next } };
    }),
  back: () =>
    set((state) => {
      const next = state.opened.slice(0, -1);
      return { opened: next, openedByView: { ...state.openedByView, [state.view]: next } };
    }),
  clearOpened: () =>
    set((state) => ({
      opened: [],
      openedByView: { ...state.openedByView, [state.view]: [] },
    })),
  navigate: (target) =>
    // En la vista de letra sobra el panel lateral con la misma letra.
    set((state) => {
      const panel = target === 'lyrics' && state.panel === 'lyrics' ? null : state.panel;
      if (target === 'explore') {
        const alreadyInExplore = state.view === 'explore' || state.view === 'search';
        if (alreadyInExplore) {
          return {
            view: 'explore',
            exploreView: 'explore',
            opened: [],
            openedByView: { ...state.openedByView, explore: [] },
            panel,
          };
        }
        const restored = state.exploreView;
        return { view: restored, opened: state.openedByView[restored] ?? [], panel };
      }
      if (target === 'search') {
        return { view: 'search', exploreView: 'search', opened: state.openedByView.search ?? [], panel };
      }
      return { view: target, opened: state.openedByView[target] ?? [], panel };
    }),
  togglePanel: (tab) => set((state) => ({ panel: state.panel === tab ? null : tab })),
  closePanel: () => set({ panel: null }),
  setQuery: (query) => set({ query }),
  setPreview: (preview) => set({ preview }),
}));
