import { useT } from '../i18n';
import type { MessageKey } from '../i18n/keys';
import styles from './view.module.css';

export function ViewHeader({ title, demo }: { title: MessageKey; demo?: boolean }) {
  const t = useT();
  return (
    <div className={styles.head}>
      <h1 className={styles.title}>{t(title)}</h1>
      {demo && <span className={styles.notice}>{t('demo.notice')}</span>}
    </div>
  );
}
