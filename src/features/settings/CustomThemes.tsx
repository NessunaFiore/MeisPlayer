import { useT } from '../../i18n';
import { setSkin } from '../../services/ipc/skin';
import { useToasts } from '../../stores/toast';
import viewStyles from '../view.module.css';
import styles from './CustomThemes.module.css';
import { TurntableThumb } from './TurntableThumb';

export function CustomThemes() {
  const t = useT();
  const push = useToasts((s) => s.push);
  return (
    <section className={viewStyles.section}>
      <h2>{t('settings.customThemes')}</h2>
      <button
        type="button"
        className={styles.card}
        onClick={() => void setSkin('vinyl').catch(() => push('error', 'toast.saveFailed'))}
      >
        <span className={styles.cover}>
          <TurntableThumb />
        </span>
        <strong>{t('theme.vinyl')}</strong>
        <small>{t('theme.vinylOnly')}</small>
        <small>{t('settings.skinHint')}</small>
      </button>
    </section>
  );
}
