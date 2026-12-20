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
  showLibrary: (tab: LibraryTab, group?: string | null) => void;
  sort: Sort;
  setSort: (sort: Sort) => void;
  view: ViewId;
  panel: PanelTab | null;
  query: string;
  preview: Preview;
  /** Colecciones abiertas dentro de la vista actual. */
  opened: Collection[];
  open: (collection: Collection) => void;
  back: () => void;
  navigate: (view: ViewId) => void;
  togglePanel: (tab: PanelTab) => void;
  closePanel: () => void;
  setQuery: (query: string) => void;
  setPreview: (preview: Preview) => void;
};

export const useUi = create<UiState>((set) => ({
  libraryTab: 'songs',
  group: null,
  showLibrary: (libraryTab, group = null) => set({ view: 'library', opened: [], libraryTab, group }),
  sort: 'titleAsc',
  setSort: (sort) => set({ sort }),
  view: 'explore',
  panel: null,
  query: '',
  preview: 'data',
  opened: [],
  open: (collection) => set((state) => ({ opened: [...state.opened, collection] })),
  back: () => set((state) => ({ opened: state.opened.slice(0, -1) })),
  navigate: (view) =>
    // En la vista de letra sobra el panel lateral con la misma letra.
    set((state) => ({ view, opened: [], panel: view === 'lyrics' && state.panel === 'lyrics' ? null : state.panel })),
  togglePanel: (tab) => set((state) => ({ panel: state.panel === tab ? null : tab })),
  closePanel: () => set({ panel: null }),
  setQuery: (query) => set({ query }),
  setPreview: (preview) => set({ preview }),
}));
