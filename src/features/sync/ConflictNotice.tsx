import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { sync } from '../../services/ipc/sync';
import { useSyncConflicts } from '../../services/queries/sync';
import { subjectOf, valueOf } from './conflict';
import styles from './notices.module.css';

const when = (at: number) => new Date(at).toLocaleString(undefined, { dateStyle: 'short', timeStyle: 'short' });

/** The same thing was changed on two devices. The latest is already in use; the user may prefer the other. */
export function ConflictNotice() {
  const t = useT();
  const report = useReport();
  const client = useQueryClient();
  const [later, setLater] = useState<string[]>([]);
  const conflict = useSyncConflicts().data?.find((c) => !later.includes(c.id));
  if (!conflict) return null;
  const choose = async (option: number) => {
    await report(sync.choose(conflict.id, option));
    await client.invalidateQueries({ queryKey: ['sync', 'conflicts'] });
  };
  return (
    <aside className={styles.card} role="status">
      <span className={styles.from}>{t('sync.clash')}</span>
      <strong className={styles.title}>{subjectOf(conflict, t)}</strong>
      <div className={styles.options}>
        {conflict.options.map((option, index) => (
          <Button key={option.at} variant={index === 0 ? 'primary' : undefined} onClick={() => void choose(index)}>
            {valueOf(conflict, option, t)}
            <small>
              {t('sync.option', { device: option.device, when: when(option.at) })}
              {index === 0 && ` · ${t('sync.latest')}`}
            </small>
          </Button>
        ))}
        <Button onClick={() => setLater((seen) => [...seen, conflict.id])}>{t('sync.dismiss')}</Button>
      </div>
    </aside>
  );
}
