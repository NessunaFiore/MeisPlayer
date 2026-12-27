import { Toggle } from '../../components/ui/Toggle/Toggle';
import { useT } from '../../i18n';
import type { Settings } from '../../types/generated/Settings';
import styles from '../view.module.css';
import { useSaveSettings } from './useSaveSettings';

export function DiscordSection({ settings }: { settings: Settings }) {
  const t = useT();
  const save = useSaveSettings();
  return (
    <section className={styles.section}>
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
