import type { Job } from '../../types/generated/Job';

/** Los fallos arriba; el resto conserva su orden. */
export function failuresFirst(jobs: Job[]): Job[] {
  return [...jobs].sort((a, b) => Number(b.status === 'failed') - Number(a.status === 'failed'));
}

export function isActive(job: Job): boolean {
  return job.status === 'downloading' || job.status === 'converting';
}

/** Completada: se queda sin marcar. */
export function isDone(job: Job): boolean {
  return job.status === 'done' || job.status === 'skipped';
}

export function finished(jobs: Job[]): { done: number; total: number } {
  const done = jobs.filter(isDone).length;
  return { done, total: done + jobs.filter((job) => job.selected && !isDone(job)).length };
}
