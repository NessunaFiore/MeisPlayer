import type { MessageKey } from '../../i18n/keys';
import type { Job } from '../../types/generated/Job';
import { isDone } from './jobs';

/** Con más fallos seguidos basta el resumen del final. */
const FAILURES_SHOWN = 3;

export type Notice = { kind: 'info' | 'error'; key: MessageKey; params: Record<string, string>; reason?: string };

/** Qué decir de una descarga: cada fallo al ocurrir y un resumen al terminar. */
export class Notices {
  private done: string[] = [];
  private failed = 0;

  job(job: Job): Notice | null {
    if (isDone(job)) this.done.push(job.song.title);
    if (job.status !== 'failed') return null;
    this.failed += 1;
    if (this.failed > FAILURES_SHOWN) return null;
    return { kind: 'error', key: 'toast.downloadFailed', params: { title: job.song.title }, reason: job.reason ?? 'generic' };
  }

  batch(running: boolean): Notice | null {
    if (running) return null;
    const { done, failed } = this;
    this.done = [];
    this.failed = 0;
    const [title] = done;
    if (failed > 0) {
      // De una sola canción ya se dijo que falló.
      if (title === undefined && failed === 1) return null;
      return { kind: 'error', key: 'toast.downloadPartial', params: { done: String(done.length), failed: String(failed) } };
    }
    if (title === undefined) return null;
    return done.length === 1
      ? { kind: 'info', key: 'toast.downloadedOne', params: { title } }
      : { kind: 'info', key: 'toast.downloadedMany', params: { count: String(done.length) } };
  }
}
