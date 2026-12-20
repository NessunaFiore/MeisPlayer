import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Slider } from '../../components/ui/Slider/Slider';
import { Toggle } from '../../components/ui/Toggle/Toggle';
import { useReport } from '../../hooks/useReport';
import { useT } from '../../i18n';
import { autostart } from '../../services/ipc/autostart';
import type { Settings } from '../../types/generated/Settings';
import styles from '../view.module.css';
import { useSaveSettings } from './useSaveSettings';

export function IntegrationsSection({ settings }: { settings: Settings }) {
  const t = useT();
  const save = useSaveSettings();
  const report = useReport();
  const client = useQueryClient();
  const boot = useQuery({ queryKey: ['autostart'], queryFn: autostart.get });
  const startWithWindows = (on: boolean) =>
    void report(autostart.set(on).then(() => client.invalidateQueries({ queryKey: ['autostart'] })));
  return (
    <section className={styles.section}>
      <h2>{t('settings.windows')}</h2>
      <Toggle label={t('settings.autostart')} checked={boot.data ?? false} onChange={startWithWindows} />
      <Toggle label={t('settings.closeToTray')} checked={settings.closeToTray} onChange={(closeToTray) => save({ closeToTray })} />
      <Toggle label={t('settings.notifications')} checked={settings.notifications} onChange={(notifications) => save({ notifications })} />
      {settings.skin === 'standard' && (
        <>
          <span className={styles.muted}>{t('settings.glass', { value: String(settings.glass) })}</span>
          <Slider min={0} max={100} step={5} value={settings.glass} label={t('settings.glass', { value: String(settings.glass) })} onChange={(glass) => save({ glass })} />
        </>
      )}
      <h2>Discord</h2>
      <Toggle label={t('settings.discord')} checked={settings.discord} onChange={(discord) => save({ discord })} />
      {settings.discord && (
        <>
          <Toggle label={t('settings.discordHide')} checked={settings.discordHideTitle} onChange={(discordHideTitle) => save({ discordHideTitle })} />
          <Toggle label={t('settings.discordLyrics')} checked={settings.discordLyrics} onChange={(discordLyrics) => save({ discordLyrics })} />
        </>
      )}
    </section>
  );
}
