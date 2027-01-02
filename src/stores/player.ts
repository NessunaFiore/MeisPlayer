import { create } from 'zustand';
import { subscribe } from '../services/ipc/events';
import { link } from '../services/ipc/link';
import { player, queue } from '../services/ipc/player';
import type { LinkStatus } from '../types/generated/LinkStatus';
import type { PlayerState } from '../types/generated/PlayerState';
import type { QueueSnapshot } from '../types/generated/QueueSnapshot';
import { activePhone, phonePlayer, phoneQueue } from './phonePlayer';

interface Own {
  player: PlayerState;
  queue: QueueSnapshot;
}

interface Mirror extends Own {
  /** El teléfono que lleva la música; entonces `player` y `queue` son los suyos. */
  away: { id: string; name: string } | null;
  /** Lo que hay puesto en este equipo, lleve quien lleve la música. */
  here: PlayerState;
}

const idle: PlayerState = {
  status: 'idle', item: null, positionMs: 0, durationMs: null, volume: 0.7, muted: false, error: null,
};
const empty: QueueSnapshot = {
  items: [], currentItemId: null, playedIds: [], upcomingIds: [], suggestions: [], shuffle: false, repeat: 'off', version: 0,
};

/** Espejo del backend: la cola y el estado los decide Rust. */
export const usePlayer = create<Mirror>(() => ({ player: idle, queue: empty, away: null, here: idle }));

export function connectPlayer(): () => void {
  let own: Own = { player: idle, queue: empty };
  let heard: { status: LinkStatus; at: number } | null = null;
  const show = () => {
    const phone = activePhone(heard?.status);
    if (!phone || !heard) {
      usePlayer.setState({ ...own, away: null, here: own.player });
      return;
    }
    const there = phonePlayer(phone, performance.now() - heard.at);
    usePlayer.setState({
      // Ya se pidió que suene aquí.
      player: heard.status.bringing ? { ...there, status: 'loading' } : there,
      queue: phoneQueue(phone),
      away: { id: phone.id, name: phone.name },
      here: own.player,
    });
  };
  const change = (next: Partial<Own>) => {
    own = { ...own, ...next };
    show();
  };
  const hear = (status: LinkStatus) => {
    heard = { status, at: performance.now() };
    show();
  };
  const stops = [
    subscribe<PlayerState>('player://state', (next) => change({ player: next })),
    subscribe<{ positionMs: number; durationMs: number | null }>('player://position', (next) =>
      change({ player: { ...own.player, ...next } }),
    ),
    subscribe<QueueSnapshot>('queue://changed', (next) => change({ queue: next })),
    subscribe<LinkStatus>('link://changed', hear),
  ];
  // El teléfono informa cada pocos segundos: entre medias el tiempo avanza solo.
  const clock = setInterval(() => {
    const phone = activePhone(heard?.status);
    if (phone?.playback?.playing && heard) {
      usePlayer.setState({ player: phonePlayer(phone, performance.now() - heard.at) });
    }
  }, 500);
  void player.state().then((next) => change({ player: next }));
  void queue.snapshot().then((next) => change({ queue: next }));
  void link.status().then(hear);
  return () => {
    clearInterval(clock);
    stops.forEach((stop) => stop());
  };
}
