import { useRef } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { useT } from '../../i18n';
import { useReport } from '../../hooks/useReport';
import { downloads } from '../../services/ipc/downloads';
import { useSetBatch } from '../../services/queries/downloads';
import type { Batch } from '../../types/generated/Batch';
import { failuresFirst, finished } from './jobs';
import { JobRow } from './JobRow';
import styles from './Downloads.module.css';

export function JobList({ batch }: { batch: Batch }) {
  const t = useT();
  const report = useReport();
  const setBatch = useSetBatch();
  const list = useRef<HTMLUListElement>(null);
  if (batch.jobs.length === 0) return <EmptyState text={t('downloads.empty')} />;
  const jobs = failuresFirst(batch.jobs);
  const all = jobs.every((job) => job.selected);
  const count = finished(batch.jobs);
  const select = (ids: number[], selected: boolean) =>
    void report(downloads.select(ids, selected).then(setBatch));
  const center = () =>
    list.current?.querySelector('[data-active]')?.scrollIntoView({ block: 'center', behavior: 'smooth' });
  return (
    <>
      <div className={styles.bar}>
        <Button onClick={() => select(jobs.map((job) => job.id), !all)}>
          {t(all ? 'downloads.selectNone' : 'downloads.selectAll')}
        </Button>
        {batch.running && <Button onClick={center}>{t('downloads.center')}</Button>}
        <span className={styles.muted}>
          {t('downloads.count', { done: String(count.done), total: String(count.total) })}
        </span>
      </div>
      <ul className={styles.list} ref={list}>
        {jobs.map((job) => (
          <JobRow key={job.id} job={job} locked={batch.running} onSelect={(on) => select([job.id], on)} />
        ))}
      </ul>
    </>
  );
}
