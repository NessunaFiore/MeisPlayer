import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Button } from '../../components/ui/Button/Button';
import { Toggle } from '../../components/ui/Toggle/Toggle';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { history } from '../../services/ipc/explore';
import type { Settings } from '../../types/generated/Settings';
import styles from '../view.module.css';
import { useSaveSettings } from './useSaveSettings';

export function PrivacySection({ settings }: { settings: Settings }) {
  const t = useT();
  const save = useSaveSettings();
  const report = useReport();
  const client = useQueryClient();
  const count = useQuery({ queryKey: ['history'], queryFn: history.count, gcTime: 0 });
  const [confirming, setConfirming] = useState(false);
  const clear = async () => {
    if (!confirming) return setConfirming(true);
    setConfirming(false);
    await report(history.clear());
    await client.invalidateQueries({ queryKey: ['history'] });
    await client.invalidateQueries({ queryKey: ['explore'] });
  };
  return (
    <section className={styles.section}>
      <h2>{t('settings.privacy')}</h2>
      <Toggle
        label={t('settings.history')}
        checked={settings.historyEnabled}
        onChange={(historyEnabled) => save({ historyEnabled })}
      />
      <Toggle
        label={t('settings.lyricsOnline')}
        checked={settings.lyricsOnline}
        onChange={(lyricsOnline) => save({ lyricsOnline })}
      />
      <span className={styles.muted}>{t('settings.historyCount', { count: String(count.data ?? 0) })}</span>
      <Button onClick={() => void clear()}>
        {t(confirming ? 'settings.historyConfirm' : 'settings.historyClear')}
      </Button>
    </section>
  );
}
