import { describe, expect, it } from 'vitest';
import type { Track } from '../../types/generated/Track';
import { sortTracks } from './sort';

const track = (title: string, artist: string, durationMs: number) => ({ title, artists: [artist], album: null, durationMs }) as unknown as Track;
const songs = [track('b', 'Zoe', 2), track('a10', 'Ana', 3), track('a2', 'Mia', 1)];
const titles = (list: Track[]) => list.map((t) => t.title);

describe('sortTracks', () => {
  it('ordena por nombre en ambos sentidos, con números naturales', () => {
    expect(titles(sortTracks(songs, 'titleAsc'))).toEqual(['a2', 'a10', 'b']);
    expect(titles(sortTracks(songs, 'titleDesc'))).toEqual(['b', 'a10', 'a2']);
  });
  it('ordena por artista y por duración sin tocar la lista', () => {
    expect(titles(sortTracks(songs, 'artist'))).toEqual(['a10', 'a2', 'b']);
    expect(titles(sortTracks(songs, 'longest'))).toEqual(['a10', 'b', 'a2']);
    expect(titles(songs)).toEqual(['b', 'a10', 'a2']);
  });
});
