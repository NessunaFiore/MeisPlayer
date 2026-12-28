import { create } from 'zustand';
import { subscribe } from '../services/ipc/events';
import { player, queue } from '../services/ipc/player';
import type { PlayerState } from '../types/generated/PlayerState';
import type { QueueSnapshot } from '../types/generated/QueueSnapshot';

type Mirror = { player: PlayerState; queue: QueueSnapshot };

/** Espejo del backend: la cola y el estado los decide Rust. */
export const usePlayer = create<Mirror>(() => ({
  player: {
    status: 'idle', item: null, positionMs: 0, durationMs: null, volume: 0.7, muted: false, error: null,
  },
  queue: { items: [], currentItemId: null, playedIds: [], upcomingIds: [], suggestions: [], shuffle: false, repeat: 'off', version: 0 },
}));

export function connectPlayer(): () => void {
  const stops = [
    subscribe<PlayerState>('player://state', (next) => usePlayer.setState({ player: next })),
    subscribe<{ positionMs: number; durationMs: number | null }>('player://position', (next) =>
      usePlayer.setState((s) => ({ player: { ...s.player, ...next } })),
    ),
    subscribe<QueueSnapshot>('queue://changed', (next) => usePlayer.setState({ queue: next })),
  ];
  void player.state().then((next) => usePlayer.setState({ player: next }));
  void queue.snapshot().then((next) => usePlayer.setState({ queue: next }));
  return () => stops.forEach((stop) => stop());
}
