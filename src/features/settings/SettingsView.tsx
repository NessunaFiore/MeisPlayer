import { Select } from '../../components/ui/Select/Select';
import { ErrorState } from '../../components/ui/StateView/StateView';
import { useT } from '../../i18n';
import { ToolSection } from './ToolSection';
import { useSettings } from '../../services/queries/settings';
import styles from '../view.module.css';
import { ViewHeader } from '../ViewHeader';
import { DiagnosticsSection } from './DiagnosticsSection';
import { DiscordSection } from './DiscordSection';
import { EasterEgg } from './EasterEgg';
import { IntegrationsSection } from './IntegrationsSection';
import { AccountSection } from './AccountSection';
import { LinkSection } from './LinkSection';
import { LANGUAGES } from './languages';
import { PrivacySection } from './PrivacySection';
import { SpotifySection } from './SpotifySection';
import { StreamingSection } from './StreamingSection';
import { SyncSection } from './SyncSection';
import { CustomThemes } from './CustomThemes';
import { ThemeSection } from './ThemeSection';
import { useSaveSettings } from './useSaveSettings';

export function SettingsView() {
  const t = useT();
  const settings = useSettings();
  const save = useSaveSettings();
  return (
    <div className={styles.view}>
      <ViewHeader title="nav.settings" />
      {settings.data ? (
        <>
          <ThemeSection settings={settings.data} />
          <CustomThemes />
          <section className={styles.section}>
            <Select
              label={t('settings.language')}
              value={settings.data.language ?? 'es'}
              options={LANGUAGES}
              onChange={(language) => save({ language })}
            />
          </section>
          <AccountSection settings={settings.data} />
          <SpotifySection />
          <DiscordSection settings={settings.data} />
          <LinkSection settings={settings.data} />
          <SyncSection />
          <StreamingSection settings={settings.data} />
          <IntegrationsSection settings={settings.data} />
          <PrivacySection settings={settings.data} />
          <ToolSection />
          <DiagnosticsSection />
          <EasterEgg />
        </>
      ) : (
        <ErrorState onRetry={() => void settings.refetch()} />
      )}
    </div>
  );
}
