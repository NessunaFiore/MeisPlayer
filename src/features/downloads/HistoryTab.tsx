import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { QueryView } from '../../components/ui/StateView/QueryView';
import { EmptyState } from '../../components/ui/StateView/StateView';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { downloads } from '../../services/ipc/downloads';
import { useDownloadHistory } from '../../services/queries/downloads';
import { emptyFilter, filterHistory } from './historyFilter';
import { HistoryFilters } from './HistoryFilters';
import { HistorySkeleton } from './HistorySkeleton';
import { HistoryRow } from './HistoryRow';
import styles from './Downloads.module.css';

const PAGE = 50;

export function HistoryTab() {
  const t = useT();
  const report = useReport();
  const history = useDownloadHistory();
  const [filter, setFilter] = useState(emptyFilter);
  const [shown, setShown] = useState(PAGE);
  const [confirming, setConfirming] = useState(false);
  const after = async (action: Promise<unknown>) => {
    await report(action);
    await history.refetch();
  };
  const clear = () => {
    if (!confirming) return setConfirming(true);
    setConfirming(false);
    void after(downloads.removeHistory(null));
  };
  return (
    <QueryView query={history} skeleton={<><div inert><HistoryFilters value={filter} onChange={setFilter} /></div><HistorySkeleton /></>}>
      {(records) => {
        const found = filterHistory(records, filter);
        return (
          <>
            <HistoryFilters value={filter} onChange={(next) => { setFilter(next); setShown(PAGE); }} />
            {found.length === 0 ? (
              <EmptyState />
            ) : (
              <ul className={styles.list}>
                {found.slice(0, shown).map((record) => (
                  <HistoryRow key={record.id} record={record} onChange={after} />
                ))}
              </ul>
            )}
            <div className={styles.bar}>
              {found.length > shown && (
                <Button onClick={() => setShown(shown + PAGE)}>{t('downloads.more')}</Button>
              )}
              <Button onClick={clear} onBlur={() => setConfirming(false)}>
                {t(confirming ? 'downloads.historyConfirm' : 'downloads.historyClear')}
              </Button>
            </div>
          </>
        );
      }}
    </QueryView>
  );
}
