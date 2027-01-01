import { ChevronDown } from 'lucide-react';
import { useEffect, useRef, type ReactNode } from 'react';
import walkmanUrl from '../../assets/cd/cdlid-0.webp';
import { useT } from '../../i18n';
import type { MessageKey } from '../../i18n/keys';
import { setSkin } from '../../services/ipc/skin';
import { useNews } from '../../stores/news';
import { useToasts } from '../../stores/toast';
import type { Skin } from '../../types/generated/Skin';
import viewStyles from '../view.module.css';
import styles from './CustomThemes.module.css';
import { TurntableThumb } from './TurntableThumb';

const THEMES: { skin: Skin; name: MessageKey; thumb: ReactNode }[] = [
  { skin: 'vinyl', name: 'theme.vinyl', thumb: <TurntableThumb /> },
  { skin: 'cd', name: 'theme.cd', thumb: <img className={styles.walkman} src={walkmanUrl} alt="" draggable={false} /> },
];

/** Cerrado al entrar: cada tema con aspecto propio ocupa una tarjeta. */
export function CustomThemes() {
  const t = useT();
  const push = useToasts((s) => s.push);
  const group = useRef<HTMLDetailsElement>(null);
  const wanted = useNews((s) => s.themes);
  useEffect(() => {
    if (!wanted || !group.current) return;
    group.current.open = true;
    group.current.scrollIntoView({ block: 'center' });
    useNews.getState().showThemes(false);
  }, [wanted]);
  return (
    <details ref={group} className={`${viewStyles.section} ${styles.group}`}>
      <summary className={styles.title}>
        <h2>{t('settings.customThemes')}</h2>
        <ChevronDown aria-hidden />
      </summary>
      <p className={styles.note}>{t('settings.skinOffline')} {t('settings.skinHint')}</p>
      <div className={styles.cards}>
        {THEMES.map(({ skin, name, thumb }) => (
          <button key={skin} type="button" className={styles.card} onClick={() => void setSkin(skin).catch(() => push('error', 'toast.saveFailed'))}>
            <span className={styles.cover}>{thumb}</span>
            <strong>{t(name)}</strong>
            <small>{t('theme.vinylOnly')}</small>
          </button>
        ))}
      </div>
    </details>
  );
}
