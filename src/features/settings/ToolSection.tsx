import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { downloads } from '../../services/ipc/downloads';
import styles from '../view.module.css';

/** yt-dlp es lo que deja de funcionar cuando YouTube cambia algo. */
export function ToolSection() {
  const t = useT();
  const report = useReport();
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState('');
  const update = async () => {
    setBusy(true);
    await report(downloads.updateTool().then(setVersion));
    setBusy(false);
  };
  return (
    <section className={styles.section}>
      <h2>yt-dlp</h2>
      <p className={styles.muted} aria-live="polite">{version ? t('downloads.updated', { version }) : t('settings.toolHint')}</p>
      <Button disabled={busy} onClick={() => void update()}>{busy ? t('state.loading') : t('downloads.update')}</Button>
    </section>
  );
}
