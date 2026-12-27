import { describe, expect, it } from 'vitest';
import type { DownloadRecord } from '../../types/generated/DownloadRecord';
import type { Job } from '../../types/generated/Job';
import { emptyFilter, filterHistory } from './historyFilter';
import { failuresFirst, finished } from './jobs';

const record = (title: string, artist: string, date: string, failed = false): DownloadRecord => ({
  id: title.length,
  song: {
    title, artist, album: '', year: '', durationMs: 0, coverUrl: null, videoId: null, link: '', origin: 'spotify',
  },
  format: 'mp3',
  path: '',
  failed,
  reason: '',
  date,
  missing: false,
});

describe('historial', () => {
  const all = [record('Árbol', 'Zoe', '2026-03-02T10:00:00'), record('Barco', 'Ana', '2026-01-01T10:00:00', true)];

  it('filtra sin acentos, por estado y por fechas', () => {
    expect(filterHistory(all, { ...emptyFilter, text: 'arbol' })).toHaveLength(1);
    expect(filterHistory(all, { ...emptyFilter, status: 'failed' })[0]?.song.title).toBe('Barco');
    expect(filterHistory(all, { ...emptyFilter, from: '2026-02-01' })).toHaveLength(1);
  });

  it('ordena por artista', () => {
    expect(filterHistory(all, { ...emptyFilter, sort: 'artist' })[0]?.song.artist).toBe('Ana');
  });

  it('pone los fallos arriba y cuenta lo terminado', () => {
    const jobs = (['done', 'failed'] as const).map(
      (status, id) => ({ id, status, selected: status === 'failed' }) as Job,
    );
    expect(failuresFirst(jobs)[0]?.status).toBe('failed');
    expect(finished(jobs)).toEqual({ done: 1, total: 2 });
  });
});
