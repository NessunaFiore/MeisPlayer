import { useQuery } from '@tanstack/react-query';
import { Button } from '../../components/ui/Button/Button';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { call } from '../../services/ipc/invoke';
import styles from '../view.module.css';

/** La versión 5 sigue instalada hasta que se pida quitarla. */
export function LegacySection() {
  const t = useT();
  const report = useReport();
  const installed = useQuery({ queryKey: ['v5'], queryFn: () => call<boolean>('v5_installed') });
  if (!installed.data) return null;
  return (
    <section className={styles.section}>
      <h2>{t('about.oldTitle')}</h2>
      <p className={styles.muted}>{t('about.oldText')}</p>
      <Button onClick={() => void report(call<null>('v5_uninstall'))}>{t('about.oldRemove')}</Button>
    </section>
  );
}
