import { describe, expect, it } from 'vitest';
import type { SyncConflict } from '../../types/generated/SyncConflict';
import { subjectOf, valueOf } from './conflict';

const t = (key: string, values?: Record<string, string>) => [key, ...Object.values(values ?? {})].join(' ');
const conflict = (kind: string, subject: string, values: [string, string], list = ''): SyncConflict => ({
  id: 'x',
  kind,
  list,
  subject,
  options: values.map((value, at) => ({ value, device: 'PC', at })),
});

describe('conflict texts', () => {
  it('names the song and its list, and says what each option does', () => {
    const song = conflict('song', 'Hey', ['true', 'false'], 'Road');
    expect(subjectOf(song, t)).toBe('sync.clashSong Hey Road');
    expect(song.options.map((o) => valueOf(song, o, t))).toEqual(['sync.keep', 'sync.remove']);
  });

  it('shows the two names as they are, even one that reads like a switch', () => {
    const name = conflict('name', '', ['true', 'Trip']);
    expect(name.options.map((o) => valueOf(name, o, t))).toEqual(['true', 'Trip']);
  });

  it('uses the words of the settings screen', () => {
    const setting = conflict('setting', 'autoQueue', ['true', 'false']);
    expect(subjectOf(setting, t)).toBe('sync.clashSetting settings.autoQueue');
    expect(setting.options.map((o) => valueOf(setting, o, t))).toEqual(['sync.on', 'sync.off']);
  });
});
