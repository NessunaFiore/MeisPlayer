import { describe, expect, it } from 'vitest';
import type { QueueSnapshot } from '../../types/generated/QueueSnapshot';
import { playOrder } from './playOrder';

const items = ['a', 'b', 'c', 'd'].map((id) => ({
  itemId: id,
  track: { id, ref: { kind: 'local' as const, path: id }, title: id, artists: [], album: null, durationMs: null, coverUrl: null, coverKey: null },
}));
const snapshot = (currentItemId: string | null, upcomingIds: string[]): QueueSnapshot => ({
  items, currentItemId, upcomingIds, shuffle: true, repeat: 'off', version: 1,
});
const ids = (s: QueueSnapshot) => playOrder(s).map((item) => item.itemId);

describe('playOrder', () => {
  it('pone primero la actual y sigue el orden de reproducción', () => {
    expect(ids(snapshot('c', ['a', 'd', 'b']))).toEqual(['c', 'a', 'd', 'b']);
  });
  it('sin canción actual deja la cola como está', () => {
    expect(ids(snapshot(null, []))).toEqual(['a', 'b', 'c', 'd']);
  });
});
