import { CircleAlert, Inbox } from 'lucide-react';
import { useT } from '../../../i18n';
import { Button } from '../Button/Button';
import styles from './StateView.module.css';

export function EmptyState({ text }: { text?: string }) {
  const t = useT();
  return (
    <div className={styles.state}>
      <Inbox size={40} aria-hidden />
      <h3>{t('state.emptyTitle')}</h3>
      <p>{text ?? t('state.emptyText')}</p>
    </div>
  );
}

export function ErrorState({ onRetry }: { onRetry: () => void }) {
  const t = useT();
  return (
    <div className={styles.state} role="alert">
      <CircleAlert size={40} aria-hidden />
      <h3>{t('state.errorTitle')}</h3>
      <p>{t('state.errorText')}</p>
      <Button variant="primary" onClick={onRetry}>
        {t('state.retry')}
      </Button>
    </div>
  );
}
