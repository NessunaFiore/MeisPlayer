import { Button } from '../../components/ui/Button/Button';
import { Dialog } from '../../components/ui/Dialog/Dialog';
import { useT } from '../../i18n';
import { usePatchSettings } from '../../services/queries/settings';
import { useNews } from '../../stores/news';
import { useToasts } from '../../stores/toast';
import { LANGUAGES } from '../settings/languages';
import styles from '../view.module.css';

export function LanguagePicker() {
  const t = useT();
  const patch = usePatchSettings();
  const push = useToasts((s) => s.push);
  const choose = (language: (typeof LANGUAGES)[number]['value']) => {
    // Recién instalada, todo es nuevo: no hay novedades que contar.
    useNews.getState().markSeen();
    patch.mutate({ language }, { onError: () => push('error', 'toast.saveFailed') });
  };
  return (
    <Dialog title={t('onboarding.title')}>
      <div className={styles.view}>
        <p className={styles.muted}>{t('onboarding.text')}</p>
        <div className={styles.row}>
          {LANGUAGES.map(({ value, label }) => (
            <Button key={value} onClick={() => choose(value)}>
              {label}
            </Button>
          ))}
        </div>
      </div>
    </Dialog>
  );
}
