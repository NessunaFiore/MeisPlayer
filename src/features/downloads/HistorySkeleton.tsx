import { CoverBlock, TextLine } from '../../components/ui/Skeleton/Skeleton';
import styles from './downloads.module.css';

export function HistorySkeleton() {
  return (
    <ul className={styles.list} aria-hidden>
      {Array.from({ length: 10 }, (_, index) => (
        <li key={index} className={styles.entry}>
          <CoverBlock className={styles.cover} />
          <span className={styles.names}>
            <TextLine width={index % 2 ? '45%' : '60%'} />
            <TextLine width={index % 2 ? '30%' : '25%'} />
          </span>
          <TextLine width="80px" />
          <TextLine width="50%" />
          <span className={styles.actions} style={{ width: 'calc(var(--size-control) * 4)' }} />
        </li>
      ))}
    </ul>
  );
}
