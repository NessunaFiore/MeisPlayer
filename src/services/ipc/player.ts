import type { PlayerState } from '../../types/generated/PlayerState';
import type { QueueSnapshot } from '../../types/generated/QueueSnapshot';
import type { RepeatMode } from '../../types/generated/RepeatMode';
import type { Track } from '../../types/generated/Track';
import { call } from './invoke';

export const player = {
  state: () => call<PlayerState>('player_state'),
  toggle: () => call<null>('player_toggle'),
  next: () => call<null>('player_next'),
  previous: () => call<null>('player_previous'),
  seek: (positionMs: number) => call<null>('player_seek', { positionMs: Math.round(positionMs) }),
  setVolume: (value: number) => call<null>('player_set_volume', { value }),
  setMuted: (muted: boolean) => call<null>('player_set_muted', { muted }),
};

export const queue = {
  snapshot: () => call<QueueSnapshot>('queue_snapshot'),
  replace: (tracks: Track[], startIndex: number) =>
    call<null>('queue_replace', { tracks, startIndex, autoplay: true }),
  /** Carga la cola posicionada en `startIndex` sin iniciar la reproducción. */
  load: (tracks: Track[], startIndex: number) =>
    call<null>('queue_replace', { tracks, startIndex, autoplay: false }),
  playNow: (track: Track) => call<null>('queue_play_now', { track }),
  /** Suenan a continuación. */
  add: (tracks: Track[]) => call<null>('queue_add', { tracks }),
  remove: (itemId: string) => call<null>('queue_remove', { itemId }),
  move: (itemId: string, toIndex: number) => call<null>('queue_move', { itemId, toIndex }),
  jump: (itemId: string) => call<null>('queue_jump', { itemId }),
  playSuggestion: (trackId: string) => call<null>('queue_play_suggestion', { trackId }),
  removeSuggestion: (trackId: string) => call<null>('queue_remove_suggestion', { trackId }),
  clear: () => call<null>('queue_clear'),
  setShuffle: (on: boolean) => call<null>('queue_set_shuffle', { on }),
  setRepeat: (mode: RepeatMode) => call<null>('queue_set_repeat', { mode }),
  openFiles: (paths: string[]) => call<null>('queue_open_files', { paths }),
};
