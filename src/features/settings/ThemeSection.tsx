import { Check } from 'lucide-react';
import { Select } from '../../components/ui/Select/Select';
import { useT } from '../../i18n';
import type { Settings } from '../../types/generated/Settings';
import type { ThemeId } from '../../types/generated/ThemeId';
import viewStyles from '../view.module.css';
import styles from './ThemeSection.module.css';
import { useSaveSettings } from './useSaveSettings';

const THEMES: ThemeId[] = ['rosa', 'light', 'amoled', 'cafe', 'blancos', 'custom'];

export function ThemeSection({ settings }: { settings: Settings }) {
  const t = useT();
  const save = useSaveSettings();
  return (
    <section className={viewStyles.section}>
      <h2>{t('settings.appearance')}</h2>
      <div className={viewStyles.row} role="radiogroup" aria-label={t('settings.theme')}>
        {THEMES.map((theme) => (
          <button
            key={theme}
            type="button"
            role="radio"
            aria-checked={settings.theme === theme}
            className={styles.swatch}
            data-theme={theme === 'custom' ? undefined : theme}
            onClick={() => save({ theme })}
          >
            <span className={styles.dot}>{settings.theme === theme && <Check size={14} aria-hidden />}</span>
            {t(`theme.${theme}`)}
          </button>
        ))}
      </div>
      {settings.theme === 'custom' && (
        <div className={viewStyles.row}>
          {(['customPrimary', 'customSecondary'] as const).map((field) => (
            <label key={field} className={viewStyles.row}>
              {t(field === 'customPrimary' ? 'settings.primary' : 'settings.secondary')}
              <input type="color" value={settings[field].toLowerCase()} onChange={(e) => save({ [field]: e.target.value })} />
            </label>
          ))}
        </div>
      )}
      <Select
        label={t('settings.font')}
        value={settings.font}
        onChange={(font) => save({ font })}
        options={[
          { value: 'system', label: t('settings.fontSystem') },
          { value: 'minecraft', label: t('settings.fontMinecraft') },
        ]}
      />
    </section>
  );
}
