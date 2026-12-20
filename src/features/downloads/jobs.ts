import type { Job } from '../../types/generated/Job';

/** Los fallos arriba; el resto conserva su orden. */
export function failuresFirst(jobs: Job[]): Job[] {
  return [...jobs].sort((a, b) => Number(b.status === 'failed') - Number(a.status === 'failed'));
}

export function isActive(job: Job): boolean {
  return job.status === 'downloading' || job.status === 'converting';
}

export function finished(jobs: Job[]): { done: number; total: number } {
  const chosen = jobs.filter((job) => job.selected);
  const done = chosen.filter((job) => job.status === 'done' || job.status === 'skipped').length;
  return { done, total: chosen.length };
}
