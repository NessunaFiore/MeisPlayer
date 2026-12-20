import { Input } from '../../components/ui/Input/Input';
import { Select } from '../../components/ui/Select/Select';
import { useT } from '../../i18n';
import type { Filter } from './historyFilter';
import styles from './Downloads.module.css';

type Props = { value: Filter; onChange: (filter: Filter) => void };

export function HistoryFilters({ value, onChange }: Props) {
  const t = useT();
  const set = (patch: Partial<Filter>) => onChange({ ...value, ...patch });
  return (
    <div className={styles.bar}>
      <Input
        className={styles.grow}
        placeholder={t('downloads.filterText')}
        aria-label={t('downloads.filterText')}
        value={value.text}
        onChange={(e) => set({ text: e.target.value })}
      />
      <Input
        placeholder={t('table.artist')}
        aria-label={t('table.artist')}
        value={value.artist}
        onChange={(e) => set({ artist: e.target.value })}
      />
      <Select
        label={t('downloads.filterStatus')}
        value={value.status}
        onChange={(status) => set({ status })}
        options={[
          { value: 'all', label: t('downloads.all') },
          { value: 'done', label: t('status.completed') },
          { value: 'failed', label: t('status.error') },
          { value: 'missing', label: t('downloads.missing') },
        ]}
      />
      <Select
        label={t('downloads.sort')}
        value={value.sort}
        onChange={(sort) => set({ sort })}
        options={[
          { value: 'date', label: t('downloads.date') },
          { value: 'title', label: t('table.title') },
          { value: 'artist', label: t('table.artist') },
        ]}
      />
      <Input type="date" aria-label={t('downloads.from')} title={t('downloads.from')} value={value.from} onChange={(e) => set({ from: e.target.value })} />
      <Input type="date" aria-label={t('downloads.to')} title={t('downloads.to')} value={value.to} onChange={(e) => set({ to: e.target.value })} />
    </div>
  );
}
