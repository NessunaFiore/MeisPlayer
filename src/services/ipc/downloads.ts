import type { AudioFormat } from '../../types/generated/AudioFormat';
import type { Batch } from '../../types/generated/Batch';
import type { DownloadOptions } from '../../types/generated/DownloadOptions';
import type { DownloadRecord } from '../../types/generated/DownloadRecord';
import type { ListRef } from '../../types/generated/ListRef';
import type { SpotifyMode } from '../../types/generated/SpotifyMode';
import type { SpotifyStatus } from '../../types/generated/SpotifyStatus';
import type { Track } from '../../types/generated/Track';
import { call } from './invoke';

export type { AudioFormat, Batch, DownloadOptions, DownloadRecord };

export const downloads = {
  state: () => call<Batch>('download_state'),
  /** Ya está descargada y su archivo sigue ahí. */
  has: (videoId: string) => call<boolean>('download_has', { videoId }),
  add: (input: string) => call<Batch>('download_add', { input }),
  /** Con `options` empieza a bajar; sin ellas, solo queda en la lista. */
  addTracks: (tracks: Track[], list: ListRef | null, options: DownloadOptions | null) =>
    call<Batch>('download_tracks', { tracks, list, options }),
  select: (ids: number[], selected: boolean) => call<Batch>('download_select', { ids, selected }),
  preview: (id: number) => call<null>('download_preview', { id }),
  start: (options: DownloadOptions) => call<Batch>('download_start', { options }),
  pause: () => call<Batch>('download_pause'),
  resume: () => call<Batch>('download_resume'),
  stop: () => call<Batch>('download_stop'),
  clear: () => call<Batch>('download_clear'),
  history: () => call<DownloadRecord[]>('download_history'),
  /** Sin `id` vacía todo el historial; los archivos no se tocan. */
  removeHistory: (id: number | null) => call<null>('download_history_remove', { id }),
  retry: (id: number, options: DownloadOptions | null) => call<Batch>('download_retry', { id, options }),
  updateTool: () => call<string>('ytdlp_update'),
};

export const spotify = {
  status: () => call<SpotifyStatus>('spotify_status'),
  setMode: (mode: SpotifyMode) => call<SpotifyStatus>('spotify_set_mode', { mode }),
  setKeys: (clientId: string, clientSecret: string) =>
    call<SpotifyStatus>('spotify_set_keys', { clientId, clientSecret }),
  authorize: () => call<SpotifyStatus>('spotify_authorize'),
  forget: () => call<SpotifyStatus>('spotify_forget'),
};
