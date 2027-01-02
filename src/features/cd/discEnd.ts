import type { PlayerState } from '../../types/generated/PlayerState';
import type { QueueSnapshot } from '../../types/generated/QueueSnapshot';
import type { Disc } from './discs';

type Playing = { player: PlayerState; queue: QueueSnapshot };

/** En aleatorio y sin nada más en la cola: lo siguiente es otro disco. */
export const lastInShuffle = ({ shuffle, repeat, upcomingIds }: QueueSnapshot) => shuffle && repeat === 'off' && upcomingIds.length === 0;

/** El disco acabó solo: de sonar pasa a parado en el principio. Al pausar, el tiempo se queda donde estaba. */
export function discEnded(before: Playing, now: Playing): boolean {
  return before.player.status === 'playing' && before.player.positionMs > 0 && now.player.status === 'paused' && now.player.positionMs === 0 && lastInShuffle(now.queue);
}

/** Otro disco al azar. `chance` va de 0 a 1, sin llegar. */
export function anotherDisc(shelf: Disc[], key: string | undefined, chance: number): Disc | undefined {
  const others = shelf.filter((disc) => disc.key !== key);
  return others[Math.floor(chance * others.length)];
}
