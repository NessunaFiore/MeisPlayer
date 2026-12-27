import { useEffect } from 'react';
import { useT } from '../../i18n';
import type { Batch } from '../../services/ipc/downloads';
import { subscribe } from '../../services/ipc/events';
import { useToasts } from '../../stores/toast';
import type { Job } from '../../types/generated/Job';
import { errorKey } from '../player/errorKey';
import { Notices, type Notice } from './notices';

/** Avisa de cada fallo y del final de una descarga, sea cual sea la vista abierta. */
export function useDownloadNotices() {
  const t = useT();
  const push = useToasts((s) => s.push);
  useEffect(() => {
    const notices = new Notices();
    const show = (notice: Notice | null) => {
      if (!notice) return;
      const { kind, key, params, reason } = notice;
      if (reason === undefined) return push(kind, key, params);
      const why = errorKey(reason);
      // El mensaje genérico habla de reproducir: aquí no aporta nada.
      push(kind, key, { ...params, reason: why === 'error.generic' ? '' : t(why) });
    };
    const offJob = subscribe<Job>('download://job', (job) => show(notices.job(job)));
    const offBatch = subscribe<Batch>('download://batch', (batch) => show(notices.batch(batch.running)));
    return () => {
      offJob();
      offBatch();
    };
  }, [t, push]);
}
