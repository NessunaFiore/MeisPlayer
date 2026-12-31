import type { Collection } from '../../types/generated/Collection';
import type { Page } from '../../types/generated/Page';
import type { PageChunk } from '../../types/generated/PageChunk';
import type { PlaylistSummary } from '../../types/generated/PlaylistSummary';
import type { Track } from '../../types/generated/Track';
import { call } from './invoke';

export const explore = {
  home: () => call<Page>('explore_home'),
  browse: ({ kind, id, params, title }: Collection) => {
    if (kind === 'mix') return call<Page>('explore_mix', { id });
    if (kind === 'search') return call<Page>('explore_artist', { name: title });
    return call<Page>('explore_browse', { id, params });
  },
  more: (token: string) => call<PageChunk>('explore_more', { token }),
  startRadio: (track: Track) => call<null>('queue_start_radio', { track }),
};

export const playlists = {
  account: () => call<Collection[]>('account_playlists'),
  import: (id: string, name: string) => call<null>('playlist_import', { id, name }),
  list: () => call<PlaylistSummary[]>('playlists_list'),
  offlineTracks: () => call<Track[]>('cache_tracks'),
  tracks: (id: number) => call<Track[]>('playlist_tracks', { id }),
  remove: (id: number) => call<null>('playlist_delete', { id }),
  create: (name: string) => call<number>('playlist_create', { name }),
  rename: (id: number, name: string) => call<null>('playlist_rename', { id, name }),
  add: (id: number, tracks: Track[]) => call<null>('playlist_add', { id, tracks }),
  drop: (id: number, trackId: string) => call<null>('playlist_remove', { id, trackId }),
  move: (id: number, from: number, to: number) => call<null>('playlist_move', { id, from, to }),
  setCover: (id: number, path: string | null) => call<null>('playlist_set_cover', { id, path }),
  toggleFavorite: (track: Track) => call<boolean>('favorite_toggle', { track }),
  export: (id: number, name: string, target: string) =>
    call<null>('playlist_export', { id, name, target }),
};

export const history = {
  count: () => call<number>('history_count'),
  clear: () => call<null>('history_clear'),
};
