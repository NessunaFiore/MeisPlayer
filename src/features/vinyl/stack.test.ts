import { describe, expect, it } from 'vitest';
import type { Track } from '../../types/generated/Track';
import { pickStack } from './stack';

const songs = ['a', 'b', 'c', 'd', 'e'].map((id) => ({ id }) as Track);
const ids = (tracks: Track[]) => tracks.map((t) => t.id).join('');

describe('pila de carátulas', () => {
  it('muestra la primera canción si no hay ninguna elegida', () => {
    expect(ids(pickStack(songs, undefined, []))).toBe('abcd');
  });
  it('sigue la cola y completa con la biblioteca, dando la vuelta', () => {
    expect(ids(pickStack(songs, songs[3], [...songs.slice(1, 2), { id: 'remota' } as Track]))).toBe('dbea');
  });
  it('no repite carátulas cuando hay pocas canciones', () => {
    expect(ids(pickStack(songs.slice(0, 2), songs[1], []))).toBe('ba');
    expect(pickStack([], undefined, [])).toEqual([]);
  });
});
