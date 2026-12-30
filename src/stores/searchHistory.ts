import { create } from 'zustand';
import { persist } from 'zustand/middleware';

export type SearchScope = 'explore' | 'library';

const MAX_ITEMS = 12;

type SearchHistoryState = {
  explore: string[];
  library: string[];
  add: (scope: SearchScope, raw: string) => void;
  remove: (scope: SearchScope, term: string) => void;
  clear: (scope: SearchScope) => void;
};

export function pushTerm(list: string[], raw: string): string[] {
  const term = raw.trim();
  if (term.length < 2) return list;
  const lower = term.toLowerCase();
  const next = list.filter((item) => item.toLowerCase() !== lower);
  return [term, ...next].slice(0, MAX_ITEMS);
}

export const useSearchHistory = create<SearchHistoryState>()(
  persist(
    (set) => ({
      explore: [],
      library: [],
      add: (scope, raw) => set((state) => ({ [scope]: pushTerm(state[scope], raw) })),
      remove: (scope, term) =>
        set((state) => ({ [scope]: state[scope].filter((item) => item !== term) })),
      clear: (scope) => set({ [scope]: [] }),
    }),
    { name: 'meisplayer.search-history' },
  ),
);
