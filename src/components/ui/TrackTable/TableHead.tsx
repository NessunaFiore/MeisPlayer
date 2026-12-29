import { useT } from '../../../i18n';
import styles from './TrackTable.module.css';

export function TableHead({ numbered }: { numbered?: boolean }) {
  const t = useT();
  return (
    <div className={`${styles.row} ${styles.head}`}>
      {numbered && <span>#</span>}
      <span />
      <span>{t('table.title')}</span>
      <span>{t('table.artist')}</span>
      <span>{t('table.album')}</span>
      <span>{t('table.duration')}</span>
    </div>
  );
}
