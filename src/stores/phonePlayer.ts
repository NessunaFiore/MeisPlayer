import type { LinkDevice } from '../types/generated/LinkDevice';
import type { LinkStatus } from '../types/generated/LinkStatus';
import type { LinkTrack } from '../types/generated/LinkTrack';
import type { PlayerState } from '../types/generated/PlayerState';
import type { QueueItem } from '../types/generated/QueueItem';
import type { QueueSnapshot } from '../types/generated/QueueSnapshot';
import type { Track } from '../types/generated/Track';

const ONLY_THERE = 'away:';

/** Un archivo del teléfono: se ve aquí, pero no se puede guardar ni descargar. */
export const isOnlyThere = (track: Track) => track.id.startsWith(ONLY_THERE);

/** El teléfono que lleva la música, si no la lleva este equipo. */
export function activePhone(status: LinkStatus | undefined): LinkDevice | undefined {
  return status?.devices.find((device) => device.id === status.active && device.playback?.track);
}

function shown(track: LinkTrack): Track {
  const { videoId, ...rest } = track;
  const id = videoId ? `ytmusic:${videoId}` : `${ONLY_THERE}${track.title}|${track.artists.join(', ')}`;
  return { ...rest, id, ref: videoId ? { kind: 'stream', videoId } : { kind: 'local', path: '' }, coverKey: null };
}

/** Lo que suena en el teléfono, con la misma forma que lo de aquí. */
export function phonePlayer({ playback }: LinkDevice, elapsedMs: number): PlayerState {
  const at = (playback?.positionMs ?? 0) + (playback?.playing ? elapsedMs : 0);
  const durationMs = playback?.durationMs ?? null;
  const track = playback?.track ? shown(playback.track) : null;
  return {
    status: playback?.loading ? 'loading' : playback?.playing ? 'playing' : 'paused',
    item: track && { itemId: track.id, track },
    positionMs: durationMs ? Math.min(at, durationMs) : at,
    durationMs,
    volume: playback?.volume ?? 0,
    muted: false,
    error: null,
  };
}

/** Su cola. El número del identificador es el lugar entre las siguientes, que es como se le pide. */
export function phoneQueue({ playback, upcoming }: LinkDevice): QueueSnapshot {
  const next: QueueItem[] = upcoming.map((track, place) => ({ itemId: `away:${place}`, track: shown(track) }));
  const current = playback?.track ? shown(playback.track) : null;
  return {
    items: current ? [{ itemId: current.id, track: current }, ...next] : next,
    currentItemId: current?.id ?? null,
    playedIds: [],
    upcomingIds: next.map((item) => item.itemId),
    suggestions: [],
    shuffle: playback?.shuffle ?? false,
    repeat: playback?.repeat ?? 'off',
    version: 0,
  };
}
