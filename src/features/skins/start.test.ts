import { beforeEach, describe, expect, it, vi } from 'vitest';
import { player, queue } from '../../services/ipc/player';
import type { PlayerState } from '../../types/generated/PlayerState';
import type { QueueSnapshot } from '../../types/generated/QueueSnapshot';
import type { Track } from '../../types/generated/Track';
import { startLocal } from './start';

vi.mock('../../services/ipc/player', () => ({
  player: { state: vi.fn() },
  queue: { snapshot: vi.fn(), load: vi.fn(), remove: vi.fn(), add: vi.fn(), clear: vi.fn() },
}));

const song = (id: string, kind: 'local' | 'youtube' = 'local') => ({ id, ref: { kind, path: id } }) as unknown as Track;
const [a, b, c, online] = [song('a'), song('b'), song('c'), song('y', 'youtube')];
const saved = (current: Track | null, tracks: Track[]) => {
  const items = tracks.map((track) => ({ itemId: `q-${track.id}`, track }));
  vi.mocked(player.state).mockResolvedValue({ item: items.find((i) => i.track === current) ?? null } as PlayerState);
  vi.mocked(queue.snapshot).mockResolvedValue({ items } as unknown as QueueSnapshot);
};

beforeEach(() => vi.clearAllMocks());

describe('startLocal', () => {
  it('keeps the saved song and queue', async () => {
    saved(b, [c, b]);
    await startLocal([a, b, c], []);
    expect(queue.load).not.toHaveBeenCalled();
    expect(queue.add).not.toHaveBeenCalled();
  });

  it('drops online songs without touching the current one', async () => {
    saved(b, [online, b, c]);
    await startLocal([a, b, c], []);
    expect(vi.mocked(queue.remove).mock.calls).toEqual([['q-y']]);
    expect(queue.load).not.toHaveBeenCalled();
  });

  it('adds the library after a lone song', async () => {
    saved(b, [b]);
    await startLocal([a, b, c], []);
    expect(queue.add).toHaveBeenCalledWith([c, a]);
  });

  it('keeps the songs saved for offline', async () => {
    saved(online, [online, b, song('z', 'youtube')]);
    await startLocal([a, b], [], [online]);
    expect(vi.mocked(queue.remove).mock.calls).toEqual([['q-z']]);
    expect(queue.load).not.toHaveBeenCalled();
  });

  it('follows a lone offline song with its list, and uses it without a library', async () => {
    const other = song('w', 'youtube');
    saved(online, [online]);
    await startLocal([a, b], [], [online, other]);
    expect(queue.add).toHaveBeenCalledWith([other]);
    saved(null, []);
    await startLocal([], [], [online]);
    expect(queue.load).toHaveBeenCalledWith([online], 0);
  });

  it('starts over when the last song was online or there is none', async () => {
    saved(online, [online]);
    await startLocal([a, b], []);
    saved(null, []);
    await startLocal([a, b], []);
    expect(vi.mocked(queue.load).mock.calls).toEqual([[[a, b], 0], [[a, b], 0]]);
  });
});
