import { MonitorSmartphone } from 'lucide-react';
import type { ReactNode } from 'react';
import walkmanUrl from '../../assets/cd/cdlid-0.webp';
import { Button } from '../../components/ui/Button/Button';
import { Dialog } from '../../components/ui/Dialog/Dialog';
import { useT } from '../../i18n';
import type { MessageKey } from '../../i18n/keys';
import { NEWS, useNews } from '../../stores/news';
import { useUi } from '../../stores/ui';
import { TurntableThumb } from '../settings/TurntableThumb';
import styles from './news.module.css';

/** Lo nuevo de esta versión; sale una sola vez al abrir la app después de actualizarla. */
export function NewsDialog() {
  const t = useT();
  const { markSeen, showThemes } = useNews.getState();
  const openThemes = () => {
    markSeen();
    showThemes(true);
    useUi.getState().navigate('settings');
  };
  return (
    <Dialog title={t('news.title', { version: NEWS })} className={styles.dialog} onClose={markSeen}>
      <Item title="news.themes" text="news.themesText">
        <span className={styles.turntable}><TurntableThumb /></span>
        <img className={styles.walkman} src={walkmanUrl} alt="" draggable={false} />
      </Item>
      <Item title="news.sync" text="news.syncText">
        <MonitorSmartphone aria-hidden />
      </Item>
      <div className={styles.actions}>
        <Button variant="primary" onClick={openThemes}>{t('news.seeThemes')}</Button>
        <button type="button" className={styles.later} onClick={markSeen}>{t('news.later')}</button>
      </div>
    </Dialog>
  );
}

function Item({ title, text, children }: { title: MessageKey; text: MessageKey; children: ReactNode }) {
  const t = useT();
  return (
    <div className={styles.item}>
      <span className={styles.picture}>{children}</span>
      <div>
        <strong>{t(title)}</strong>
        <p>{t(text)}</p>
      </div>
    </div>
  );
}
