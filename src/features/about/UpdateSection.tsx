import { useEffect, useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Toggle } from '../../components/ui/Toggle/Toggle';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { subscribe } from '../../services/ipc/events';
import { updates } from '../../services/ipc/update';
import { useSettings } from '../../services/queries/settings';
import styles from '../view.module.css';
import { useSaveSettings } from '../settings/useSaveSettings';
import { useInstall, useReadyUpdate, useUpdate } from './useUpdate';

export function UpdateSection() {
  const t = useT();
  const save = useSaveSettings();
  const report = useReport();
  const settings = useSettings().data;
  const check = useUpdate(false);
  const [percent, setPercent] = useState<number | null>(null);
  const { busy: installing, setBusy } = useInstall();
  const ready = useReadyUpdate(false);
  useEffect(() => subscribe<number | null>('update://progress', setPercent), []);
  const version = check.data?.version;
  const install = () => {
    setBusy(true);
    void report(updates.install().finally(() => setBusy(false)));
  };
  const status = () => {
    if (installing && (percent === 100 || ready.data)) return t('update.restarting');
    if (installing || ready.isFetching) return t('update.downloading', { percent: String(percent ?? 0) });
    if (check.isFetching) return t('state.loading');
    if (check.isError) return t('update.failed');
    if (ready.data) return t('update.ready', { version: ready.data.version });
    if (version) return t('update.available', { version });
    return check.isFetched ? t('update.latest') : '';
  };
  return (
    <section className={styles.section}>
      <h2>{t('update.title')}</h2>
      <p className={styles.muted} aria-live="polite">{status()}</p>
      {version ? (
        <Button variant="primary" disabled={installing} onClick={install}>{t('update.install')}</Button>
      ) : (
        <Button disabled={check.isFetching} onClick={() => void check.refetch()}>{t('update.check')}</Button>
      )}
      {settings && (
        <>
          <Toggle label={t('update.automatic')} checked={settings.autoUpdate} onChange={(autoUpdate) => save({ autoUpdate })} />
          <span className={styles.muted}>{t('update.automaticHint')}</span>
          {!settings.autoUpdate && (
            <Toggle label={t('update.auto')} checked={settings.autoUpdateCheck} onChange={(autoUpdateCheck) => save({ autoUpdateCheck })} />
          )}
        </>
      )}
    </section>
  );
}
