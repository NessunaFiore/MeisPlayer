import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { downloads } from '../../services/ipc/downloads';
import { useDownloadHistory, useSetBatch } from '../../services/queries/downloads';
import { useToasts } from '../../stores/toast';
import { HistoryRow } from './HistoryRow';
import styles from './Downloads.module.css';

/** Fallos con su motivo, y la actualización de la herramienta de descarga. */
export function ReportsTab() {
  const t = useT();
  const report = useReport();
  const setBatch = useSetBatch();
  const push = useToasts((s) => s.push);
  const history = useDownloadHistory();
  const [updating, setUpdating] = useState(false);
  const [version, setVersion] = useState<string | null>(null);
  const after = async (action: Promise<unknown>) => {
    await report(action);
    await history.refetch();
  };
  const update = async () => {
    setUpdating(true);
    await report(downloads.updateTool().then(setVersion));
    setUpdating(false);
  };
  const retryAll = async (ids: number[]) => {
    for (const id of ids) await report(downloads.retry(id).then(setBatch));
    push('info', 'toast.added');
  };
  return (
    <QueryView query={history} shape="row">
      {(records) => {
        const failed = records.filter((record) => record.failed);
        return (
          <>
            <div className={styles.bar}>
              <Button disabled={updating} onClick={() => void update()}>
                {t(updating ? 'downloads.updating' : 'downloads.update')}
              </Button>
              {failed.length > 0 && (
                <Button variant="primary" onClick={() => void retryAll(failed.map((record) => record.id))}>
                  {t('downloads.retryAll')}
                </Button>
              )}
              {version && <span className={styles.muted}>{t('downloads.updated', { version })}</span>}
            </div>
            {failed.length === 0 ? (
              <EmptyState text={t('downloads.noFailures')} />
            ) : (
              <ul className={styles.list}>
                {failed.map((record) => (
                  <HistoryRow key={record.id} record={record} onChange={after} />
                ))}
              </ul>
            )}
          </>
        );
      }}
    </QueryView>
  );
}
