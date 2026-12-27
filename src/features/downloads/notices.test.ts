import { describe, expect, it } from 'vitest';
import type { Job } from '../../types/generated/Job';
import { Notices } from './notices';

const job = (title: string, status: Job['status']) => ({ song: { title }, status, reason: null }) as Job;

describe('avisos de descarga', () => {
  it('avisa al terminar una canción y no repite', () => {
    const notices = new Notices();
    expect(notices.job(job('A', 'downloading'))).toBeNull();
    expect(notices.job(job('A', 'done'))).toBeNull();
    expect(notices.batch(true)).toBeNull();
    expect(notices.batch(false)).toMatchObject({ kind: 'info', params: { title: 'A' } });
    expect(notices.batch(false)).toBeNull();
  });

  it('dice qué canción falló y resume una lista con fallos', () => {
    const notices = new Notices();
    expect(notices.job(job('A', 'failed'))).toMatchObject({ kind: 'error', params: { title: 'A' }, reason: 'generic' });
    expect(notices.batch(false)).toBeNull();
    const shown = ['B', 'C', 'D', 'E', 'F'].map((title) => notices.job(job(title, 'failed'))).filter(Boolean);
    expect(shown).toHaveLength(3);
    notices.job(job('G', 'skipped'));
    expect(notices.batch(false)).toMatchObject({ kind: 'error', params: { done: '1', failed: '5' } });
  });
});
