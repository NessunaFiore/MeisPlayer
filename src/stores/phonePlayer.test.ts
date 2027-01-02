import { describe, expect, it } from 'vitest';
import type { LinkDevice } from '../types/generated/LinkDevice';
import type { LinkTrack } from '../types/generated/LinkTrack';
import { activePhone, isOnlyThere, phonePlayer, phoneQueue } from './phonePlayer';

const song = (title: string, videoId: string | null): LinkTrack => ({
  title, artists: ['Alguien'], album: null, durationMs: 200_000, coverUrl: null, videoId,
});
const phone: LinkDevice = {
  id: 'a', name: 'Teléfono', online: true, upcoming: [song('Archivo', null)],
  playback: {
    track: song('Tema', 'abcdefghijk'), playing: true, loading: false, positionMs: 1_000, durationMs: 200_000,
    volume: 0.5, shuffle: false, repeat: 'all', party: null,
  },
};
const status = { listening: true, bringing: false, name: 'PC', address: null, code: null, qr: null, devices: [phone] };

describe('el reproductor del teléfono visto aquí', () => {
  it('solo cuenta si lleva la música', () => {
    expect(activePhone({ ...status, active: null })).toBeUndefined();
    expect(activePhone({ ...status, active: 'a' })).toBe(phone);
  });

  it('avanza sin pasarse del final', () => {
    expect(phonePlayer(phone, 3_000)).toMatchObject({ status: 'playing', positionMs: 4_000, item: { track: { id: 'ytmusic:abcdefghijk' } } });
    expect(phonePlayer(phone, 900_000).positionMs).toBe(200_000);
  });

  it('muestra su cola con el lugar de cada canción', () => {
    const queue = phoneQueue(phone);
    expect(queue).toMatchObject({ currentItemId: 'ytmusic:abcdefghijk', upcomingIds: ['away:0'], repeat: 'all' });
    expect(queue.items.map((item) => isOnlyThere(item.track))).toEqual([false, true]);
  });
});
