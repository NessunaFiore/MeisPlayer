import { describe, expect, it } from 'vitest';
import type { DownloadRecord } from '../../types/generated/DownloadRecord';
import type { Track } from '../../types/generated/Track';
import { latestLocalIndex } from './latestLocal';

function localTrack(path: string): Track {
  return {
    id: `local:${path}`,
    ref: { kind: 'local', path },
    title: path,
    artists: ['Artist'],
    album: null,
    durationMs: 120_000,
    coverUrl: null,
    coverKey: null,
  };
}

function record(path: string, extra: Partial<DownloadRecord> = {}): DownloadRecord {
  return {
    id: 1,
    song: {
      title: 'T',
      artist: 'A',
      album: '',
      year: '',
      durationMs: 0,
      coverUrl: null,
      videoId: null,
      link: '',
      origin: 'youtube',
    },
    format: 'mp3',
    path,
    failed: false,
    reason: '',
    date: '2026-01-01T00:00:00Z',
    missing: false,
    ...extra,
  };
}

describe('latestLocalIndex', () => {
  it('picks the most recent valid downloaded track ignoring case and slashes', () => {
    const songs = [localTrack('C:\\Music\\a.mp3'), localTrack('C:\\Music\\b.mp3'), localTrack('C:\\Music\\c.mp3')];
    const history = [
      record('C:\\Music\\missing.mp3', { missing: true }),
      record('C:\\Music\\failed.mp3', { failed: true }),
      record('c:/music/b.mp3'),
      record('C:\\Music\\a.mp3'),
    ];
    expect(latestLocalIndex(songs, history)).toBe(1);
  });

  it('falls back to 0 when history has no matching local track', () => {
    const songs = [localTrack('C:\\Music\\a.mp3'), localTrack('C:\\Music\\b.mp3')];
    expect(latestLocalIndex(songs, [])).toBe(0);
  });
});
