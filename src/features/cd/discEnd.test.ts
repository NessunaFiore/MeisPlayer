import { describe, expect, it } from 'vitest';
import type { PlayerState } from '../../types/generated/PlayerState';
import type { QueueSnapshot } from '../../types/generated/QueueSnapshot';
import { anotherDisc, discEnded } from './discEnd';
import type { Disc } from './discs';

const at = (status: PlayerState['status'], positionMs: number, queue: Partial<QueueSnapshot> = {}) => ({
  player: { status, positionMs } as PlayerState,
  queue: { shuffle: true, repeat: 'off', upcomingIds: [], ...queue } as QueueSnapshot,
});

describe('discEnded', () => {
  it('notices the end of the last song in shuffle', () => {
    expect(discEnded(at('playing', 190_000), at('paused', 0))).toBe(true);
  });

  it('ignores a pause, other songs waiting and the other modes', () => {
    const playing = at('playing', 190_000);
    expect(discEnded(playing, at('paused', 190_000))).toBe(false);
    expect(discEnded(at('paused', 190_000), at('paused', 0))).toBe(false);
    expect(discEnded(playing, at('paused', 0, { upcomingIds: ['b'] }))).toBe(false);
    expect(discEnded(playing, at('paused', 0, { shuffle: false }))).toBe(false);
    expect(discEnded(playing, at('paused', 0, { repeat: 'all' }))).toBe(false);
  });
});

it('never picks the same disc', () => {
  const shelf = ['a', 'b', 'c'].map((key) => ({ key }) as Disc);
  expect([0, 0.49, 0.5, 0.99].map((chance) => anotherDisc(shelf, 'b', chance)?.key)).toEqual(['a', 'a', 'c', 'c']);
  expect(anotherDisc(shelf.slice(0, 1), 'a', 0)).toBeUndefined();
});
